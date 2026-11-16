import asyncio
import json
import unittest

from app.network.protocol import FrameDecoder, encode_frame
from app.network.tcp_server import TCPServer
from app.network.udp_discovery import DISCOVERY_REQUEST, DiscoveryProtocol
from app.network.udp_sync import PlaybackSequenceTracker, validate_playback_packet


async def read_frame(reader):
    size = int.from_bytes(await reader.readexactly(4), "big")
    decoder = FrameDecoder()
    return decoder.feed(size.to_bytes(4, "big") + await reader.readexactly(size))[0]


class NetworkTransportTests(unittest.IsolatedAsyncioTestCase):
    async def test_tcp_auth_ping_and_connection_cleanup(self):
        disconnected = []
        async def authenticate(token):
            return "user-1" if token == "valid" else None

        async def handler(session, envelope, server):
            if envelope["type"] == "PING":
                await server.send(session.id, {"version": 1, "type": "PONG", "payload": {}})

        async def on_disconnect(session):
            disconnected.append(session.user_id)

        server = TCPServer(
            "127.0.0.1", 0,
            authenticate=authenticate,
            handler=handler,
            on_disconnect=on_disconnect,
        )
        await server.start()
        reader, writer = await asyncio.open_connection("127.0.0.1", server.port)
        writer.write(encode_frame({"version": 1, "type": "AUTH", "payload": {"token": "valid"}}))
        await writer.drain()
        self.assertEqual((await read_frame(reader))["type"], "AUTH_OK")
        writer.write(encode_frame({"version": 1, "type": "PING", "payload": {}}))
        await writer.drain()
        self.assertEqual((await read_frame(reader))["type"], "PONG")
        writer.close()
        await writer.wait_closed()
        for _ in range(20):
            if server.connection_count == 0:
                break
            await asyncio.sleep(0.01)
        self.assertEqual(server.connection_count, 0)
        self.assertEqual(disconnected, ["user-1"])
        await server.stop()

    def test_udp_discovery_returns_real_configuration(self):
        sent = []

        class Transport:
            def sendto(self, data, address):
                sent.append((json.loads(data), address))

        protocol = DiscoveryProtocol(
            advertised_host="192.168.1.10", tcp_port=5000, https_port=8443, udp_port=5001
        )
        protocol.connection_made(Transport())
        protocol.datagram_received(DISCOVERY_REQUEST, ("192.168.1.20", 43100))
        self.assertEqual(sent[0][0]["service"], "VIDEO_AI_SERVER")
        self.assertEqual(sent[0][0]["ip"], "192.168.1.10")
        self.assertEqual(sent[0][1], ("192.168.1.20", 43100))

    def test_udp_sync_rejects_stale_packets(self):
        packet = validate_playback_packet({
            "version": 1, "roomId": "ROOM001", "action": "PLAY",
            "position": 12.5, "sequence": 2, "sentAt": 1720000000,
            "sessionId": "client", "signature": "signed",
        })
        tracker = PlaybackSequenceTracker()
        self.assertTrue(tracker.accept(packet))
        self.assertFalse(tracker.accept(packet))

    def test_udp_sync_requires_authenticated_session(self):
        with self.assertRaisesRegex(ValueError, "sessionId"):
            validate_playback_packet({
                "version": 1, "roomId": "ROOM001", "action": "PAUSE",
                "position": 0, "sequence": 1, "sentAt": 1720000000,
            })

