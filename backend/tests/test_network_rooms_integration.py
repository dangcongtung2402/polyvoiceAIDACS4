"""Real loopback transport tests: browser gateway and raw clients share one hub."""
import asyncio
import json
import threading
import time
import sys
from pathlib import Path
import unittest
import tempfile
import subprocess
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.security import create_access_token, create_network_ticket
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import User
from app.network.application import NetworkApplication
from app.network.protocol import encode_frame
from app.network.tcp_server import TCPServer
from app.services.room_service import RoomService


class SharedRoomTransportTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)
        with self.Session() as db:
            self.owner = User(email='host@transport.test', display_name='Host', password_hash='x')
            self.guest = User(email='guest@transport.test', display_name='Guest', password_hash='x')
            db.add_all([self.owner, self.guest]); db.commit()
            self.room = RoomService().create(db, owner_id=self.owner.id, title='Shared hub')
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self.loop.run_forever, daemon=True)
        self.thread.start()
        application = NetworkApplication(settings, session_factory=self.Session)
        self.application = application
        self.server = TCPServer('127.0.0.1', 0, authenticate=application.authenticate,
                                handler=application.handle, on_disconnect=application.on_disconnect)
        self.run_async(self.server.start())
        self.host_patch = patch.object(settings, 'NETWORK_STATUS_HOST', '127.0.0.1')
        self.port_patch = patch.object(settings, 'NETWORK_TCP_PORT', self.server.port)
        self.host_patch.start(); self.port_patch.start()
        def override_db():
            with self.Session() as db:
                yield db
        app.dependency_overrides[get_db] = override_db

    def tearDown(self):
        app.dependency_overrides.clear()
        self.host_patch.stop(); self.port_patch.stop()
        self.run_async(self.server.stop())
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join(timeout=3)
        self.loop.close(); self.engine.dispose()

    def run_async(self, coroutine):
        return asyncio.run_coroutine_threadsafe(coroutine, self.loop).result(timeout=5)

    async def connect_guest(self):
        reader, writer = await asyncio.open_connection('127.0.0.1', self.server.port)
        writer.write(encode_frame({'version': 1, 'type': 'AUTH', 'payload': {
            'token': create_network_ticket(self.guest.id, settings.SECRET_KEY, 120)}}))
        await writer.drain()
        await self.read(reader)
        writer.write(encode_frame({'version': 1, 'type': 'JOIN_ROOM', 'payload': {'code': self.room.code}}))
        await writer.drain()
        await self.read(reader); await self.read(reader)
        return reader, writer

    async def read(self, reader):
        header = await asyncio.wait_for(reader.readexactly(4), timeout=3)
        return json.loads(await asyncio.wait_for(reader.readexactly(int.from_bytes(header, 'big')), timeout=3))

    def test_websocket_chat_reaches_raw_tcp_and_guest_cannot_control(self):
        reader, writer = self.run_async(self.connect_guest())
        with TestClient(app) as client:
            with client.websocket_connect(f'/api/v1/rooms/ws/{self.room.code}') as ws:
                ws.send_json({'version': 1, 'type': 'AUTH', 'payload': {
                    'token': create_access_token(self.owner.id, settings.SECRET_KEY, 300)}})
                self.assertEqual(ws.receive_json()['type'], 'ROOM_JOINED')
                ws.receive_json()  # presence
                self.run_async(self.read(reader))  # host presence on raw client
                ws.send_json({'version': 1, 'type': 'CHAT', 'payload': {'message': 'Across transports'}})
                self.assertEqual(ws.receive_json()['payload']['message'], 'Across transports')
                raw_message = self.run_async(self.read(reader))
                self.assertEqual(raw_message['payload']['displayName'], 'Host')
                self.assertEqual(raw_message['payload']['message'], 'Across transports')
                async def invalid_control():
                    writer.write(encode_frame({'version': 1, 'type': 'PLAY', 'payload': {'position': 1}}))
                    await writer.drain()
                    return await self.read(reader)
                self.assertEqual(self.run_async(invalid_control())['type'], 'ERROR')
                ws.send_json({'version': 1, 'type': 'PLAY', 'payload': {'position': 10, 'sequence': 1}})
                self.assertEqual(ws.receive_json()['payload']['sequence'], 1)
                self.run_async(self.read(reader))
                ws.send_json({'version': 1, 'type': 'PAUSE', 'payload': {'position': 12, 'sequence': 1}})
                self.assertEqual(ws.receive_json()['payload']['sequence'], 2)
                self.run_async(self.read(reader))
        async def close_guest():
            writer.close()
            await writer.wait_closed()
        self.run_async(close_guest())

    def test_real_lan_client_udp_controls_reach_passive_client_and_tcp(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'apps' / 'lan-client'))
        from polyvoice_client.client import TCPClient, UDPPlaybackClient
        from app.network.udp_sync import PlaybackSyncProtocol
        async def start_udp():
            async def apply(session, value):
                return await self.application.apply_udp(session, value, self.server)
            return await asyncio.get_running_loop().create_datagram_endpoint(
                lambda: PlaybackSyncProtocol(session_lookup=self.server.session, on_packet=apply),
                local_addr=('127.0.0.1', 0))
        transport, protocol = self.run_async(start_udp())
        port = transport.get_extra_info('sockname')[1]
        host = TCPClient('127.0.0.1', self.server.port, create_network_ticket(self.owner.id, settings.SECRET_KEY, 120))
        guest = TCPClient('127.0.0.1', self.server.port, create_network_ticket(self.guest.id, settings.SECRET_KEY, 120))
        host.socket.settimeout(3); guest.socket.settimeout(3)
        arrived = threading.Event()
        states = []
        host_udp = UDPPlaybackClient('127.0.0.1', port, host.session_id, host.udp_secret, lambda _: None)
        guest_udp = UDPPlaybackClient('127.0.0.1', port, guest.session_id, guest.udp_secret,
            lambda state: (states.append(state), arrived.set()))
        try:
            host.send('JOIN_ROOM', {'code': self.room.code}); host.receive(); host.receive()
            guest.send('JOIN_ROOM', {'code': self.room.code}); guest.receive(); guest.receive(); host.receive()
            host_udp.join(str(self.room.id)); guest_udp.join(str(self.room.id))
            deadline = time.monotonic() + 2
            while len(protocol._clients) != 2 and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertEqual(len(protocol._clients), 2)
            host_udp.send('PLAY', 15.25)
            self.assertTrue(arrived.wait(3), 'Passive guest did not receive UDP playback')
            self.assertEqual(states[0]['position'], 15.25)
            self.assertNotIn('token', states[0])
            self.assertEqual(host.receive()['type'], 'PLAYBACK')
            self.assertEqual(guest.receive()['payload']['sequence'], 1)
        finally:
            host_udp.close(); guest_udp.close(); host.close(); guest.close()
            async def stop_udp():
                protocol.close(); transport.close()
                await asyncio.sleep(.01)
            self.run_async(stop_udp())

    def test_presence_keeps_user_online_until_last_transport_disconnects(self):
        async def scenario():
            first_reader, first_writer = await self.connect_guest()
            second_reader, second_writer = await self.connect_guest()
            await self.read(first_reader)  # second connection's presence
            first_writer.close(); await first_writer.wait_closed()
            for _ in range(50):
                if self.server.connection_count == 1:
                    break
                await asyncio.sleep(.01)
            with self.Session() as db:
                from app.models import RoomMember
                member = db.query(RoomMember).filter_by(user_id=self.guest.id, room_id=self.room.id).one()
                self.assertTrue(member.is_online)
            second_writer.close(); await second_writer.wait_closed()
            for _ in range(50):
                if self.server.connection_count == 0:
                    break
                await asyncio.sleep(.01)
            with self.Session() as db:
                member = db.query(RoomMember).filter_by(user_id=self.guest.id, room_id=self.room.id).one()
                self.assertFalse(member.is_online)
                self.assertIsNone(member.left_at, 'Network disconnect must not revoke room membership')
        self.run_async(scenario())

    def test_browser_gateway_validates_internal_compose_tls_name(self):
        from test_network_tls import OPENSSL
        from app.core.config import Settings
        from app.network.tls import server_tls_context
        if not OPENSSL:
            self.skipTest('OpenSSL is required for the TLS fixture')
        with tempfile.TemporaryDirectory(prefix='polyvoice-gateway-tls-') as directory:
            cert, key = Path(directory) / 'cert.pem', Path(directory) / 'key.pem'
            subprocess.run([OPENSSL, 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
                '-keyout', str(key), '-out', str(cert), '-subj', '/CN=network',
                '-addext', 'subjectAltName=DNS:network,DNS:localhost,IP:127.0.0.1'],
                check=True, capture_output=True)
            config = Settings(_env_file=None, NETWORK_TLS_ENABLED=True,
                NETWORK_TLS_CERT_FILE=str(cert), NETWORK_TLS_KEY_FILE=str(key))
            self.run_async(self.server.stop())
            self.server = TCPServer('127.0.0.1', 0, authenticate=self.application.authenticate,
                handler=self.application.handle, on_disconnect=self.application.on_disconnect,
                ssl_context=server_tls_context(config))
            self.run_async(self.server.start())
            with patch.object(settings, 'NETWORK_TCP_PORT', self.server.port), \
                 patch.object(settings, 'NETWORK_TLS_ENABLED', True), \
                 patch.object(settings, 'NETWORK_TLS_CA_FILE', str(cert)), \
                 patch.object(settings, 'NETWORK_TLS_SERVER_NAME', 'network'):
                with TestClient(app) as client:
                    with client.websocket_connect(f'/api/v1/rooms/ws/{self.room.code}') as ws:
                        ws.send_json({'version': 1, 'type': 'AUTH', 'payload': {
                            'token': create_access_token(self.owner.id, settings.SECRET_KEY, 300)}})
                        self.assertEqual(ws.receive_json()['type'], 'ROOM_JOINED')
                        ws.receive_json()
