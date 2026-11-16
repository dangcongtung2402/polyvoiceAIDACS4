import asyncio
import json
import time
import unittest
from types import SimpleNamespace

from app.network.udp_sync import PlaybackSyncProtocol, sign_packet


class SessionSyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_registered_passive_client_receives_without_ticket_leak(self):
        sessions = {key: SimpleNamespace(id=key, room_id='room', udp_secret=key * 32)
                    for key in ['a', 'b']}
        sent = []
        states = []
        class Transport:
            def sendto(self, data, address):
                sent.append((json.loads(data), address))
        async def on_packet(session, value):
            states.append(value)
            return {'action': value['action'], 'position': value['position'], 'sequence': len(states),
                    'paused': value['action'] == 'PAUSE', 'sent_at': '2026-10-02T00:00:00+00:00'}
        protocol = PlaybackSyncProtocol(session_lookup=sessions.get, on_packet=on_packet)
        protocol.connection_made(Transport())
        def packet(sid, action, sequence):
            return sign_packet({'version': 1, 'sessionId': sid, 'roomId': 'room',
                                'action': action, 'position': 12.5, 'sequence': sequence,
                                'sentAt': time.time()}, sessions[sid].udp_secret)
        protocol.datagram_received(json.dumps(packet('b', 'REGISTER', 1)).encode(), ('127.0.0.1', 22))
        protocol.datagram_received(json.dumps(packet('a', 'REGISTER', 1)).encode(), ('127.0.0.1', 11))
        play = packet('a', 'PLAY', 2)
        protocol.datagram_received(json.dumps(play).encode(), ('127.0.0.1', 11))
        await asyncio.sleep(.02)
        self.assertEqual(len(states), 1)
        passive = [item for item, address in sent if address[1] == 22 and item.get('action') == 'PLAY']
        self.assertEqual(len(passive), 1)
        self.assertNotIn('token', passive[0])
        protocol.datagram_received(json.dumps(play).encode(), ('127.0.0.1', 11))
        tampered = packet('a', 'SEEK', 3); tampered['position'] = 300
        protocol.datagram_received(json.dumps(tampered).encode(), ('127.0.0.1', 11))
        old = packet('a', 'PAUSE', 4); old['sentAt'] -= 100
        old = sign_packet(old, sessions['a'].udp_secret)
        protocol.datagram_received(json.dumps(old).encode(), ('127.0.0.1', 11))
        await asyncio.sleep(.02)
        self.assertEqual(len(states), 1)
        protocol.close()
