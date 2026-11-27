import asyncio
import tempfile
import unittest
import uuid
from unittest.mock import patch
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from starlette.websockets import WebSocketDisconnect

from app.core.config import settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import AudioTrack, ChatMessage, User, Video
from app.realtime.room_manager import RoomConnectionManager


class FakeSocket:
    def __init__(self):
        self.messages = []

    async def send_json(self, message):
        self.messages.append(message)


class RoomConnectionManagerTests(unittest.TestCase):
    def test_multiple_tabs_count_once_and_broadcast_is_room_scoped(self):
        async def scenario():
            manager = RoomConnectionManager()
            room_a, room_b, user = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
            first, second, other = FakeSocket(), FakeSocket(), FakeSocket()
            await manager.connect(room_a, user, first)
            await manager.connect(room_a, user, second)
            await manager.connect(room_b, user, other)
            self.assertEqual(await manager.members(room_a), {user})
            await manager.broadcast(room_a, {"type": "CHAT"})
            self.assertEqual(len(first.messages), 1)
            self.assertEqual(len(second.messages), 1)
            self.assertEqual(other.messages, [])
            self.assertFalse(await manager.disconnect(room_a, user, first))
            self.assertTrue(await manager.disconnect(room_a, user, second))

        asyncio.run(scenario())

    def test_reconnect_cancels_pending_disconnect_grace(self):
        async def scenario():
            manager = RoomConnectionManager()
            room_id, user_id = uuid.uuid4(), uuid.uuid4()
            fired = []

            async def callback():
                fired.append(True)

            await manager.schedule_grace_cancel(
                room_id, user_id, callback, delay_seconds=0.01
            )
            await manager.connect(room_id, user_id, FakeSocket())
            await asyncio.sleep(0.03)
            self.assertEqual(fired, [])

        asyncio.run(scenario())


class WatchRoomWebSocketContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(cls.engine)
        cls.Session = sessionmaker(bind=cls.engine, expire_on_commit=False)

        def override_db():
            with cls.Session() as db:
                yield db

        app.dependency_overrides[get_db] = override_db
        cls.owner_client = TestClient(app)
        owner = cls.owner_client.post(
            "/api/v1/auth/register",
            json={"email": "ws-owner@test.local", "password": "strong-password", "display_name": "Owner"},
        ).json()
        cls.owner_token = owner["access_token"]
        cls.owner_client.headers.update({"Authorization": f"Bearer {cls.owner_token}"})
        cls.member_client = TestClient(app)
        member = cls.member_client.post(
            "/api/v1/auth/register",
            json={"email": "ws-member@test.local", "password": "strong-password", "display_name": "Member"},
        ).json()
        cls.member_token = member["access_token"]
        cls.member_client.headers.update({"Authorization": f"Bearer {cls.member_token}"})
        settings.STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
        cls.media_dir = tempfile.TemporaryDirectory(prefix="polyvoice-ws-", dir=settings.STORAGE_ROOT)

    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.clear()
        cls.media_dir.cleanup()
        cls.engine.dispose()

    def create_room(self):
        with self.Session() as db:
            owner = db.query(User).filter_by(email="ws-owner@test.local").one()
            path = Path(self.media_dir.name) / f"{uuid.uuid4()}.mp4"
            path.write_bytes(b"video")
            video = Video(
                user_id=owner.id,
                title="Room video",
                original_filename=path.name,
                source_path=str(path),
                status="completed",
            )
            video.audio_tracks.append(
                AudioTrack(language_code="en", is_original=True, video_path=str(path), status="ready")
            )
            db.add(video)
            db.commit()
            video_id = str(video.id)
        response = self.owner_client.post(
            "/api/v1/rooms", json={"name": "Socket room", "video_id": video_id}
        )
        self.assertEqual(response.status_code, 201, response.text)
        return response.json()

    @staticmethod
    def auth_frame(room_id, token):
        return {"type": "AUTH", "roomId": room_id, "payload": {"token": token}, "sentAt": 1}

    def test_first_frame_must_authenticate(self):
        with self.assertRaises(WebSocketDisconnect) as raised:
            with self.owner_client.websocket_connect(
                "/api/v1/ws/rooms/00000000-0000-0000-0000-000000000000"
            ) as socket:
                socket.send_json({"type": "PING", "roomId": str(uuid.uuid4()), "payload": {}, "sentAt": 1})
                socket.receive_json()
        self.assertEqual(raised.exception.code, 4401)

    def test_non_member_is_rejected(self):
        room = self.create_room()
        with self.assertRaises(WebSocketDisconnect) as raised:
            with self.member_client.websocket_connect(f"/api/v1/ws/rooms/{room['id']}") as socket:
                socket.send_json(self.auth_frame(room["id"], self.member_token))
                socket.receive_json()
        self.assertEqual(raised.exception.code, 4403)

    def test_room_state_members_ping_and_server_derived_chat_identity(self):
        room = self.create_room()
        with self.owner_client.websocket_connect(f"/api/v1/ws/rooms/{room['id']}") as socket:
            socket.send_json(self.auth_frame(room["id"], self.owner_token))
            state = socket.receive_json()
            members = socket.receive_json()
            self.assertEqual(state["type"], "ROOM_STATE")
            self.assertEqual(members["type"], "MEMBERS")
            self.assertEqual(members["payload"]["members"][0]["displayName"], "Owner")
            socket.send_json({"type": "PING", "roomId": room["id"], "payload": {}, "sentAt": 2})
            self.assertEqual(socket.receive_json()["type"], "PONG")
            socket.send_json(
                {
                    "type": "CHAT",
                    "roomId": room["id"],
                    "userId": str(uuid.uuid4()),
                    "payload": {"message": " hello "},
                    "sentAt": 3,
                }
            )
            chat = socket.receive_json()
            self.assertEqual(chat["type"], "CHAT")
            self.assertEqual(chat["userId"], room["host_user_id"])
            self.assertEqual(chat["payload"]["message"], "hello")
        with self.Session() as db:
            saved = db.query(ChatMessage).filter_by(room_id=uuid.UUID(room["id"])).one()
            self.assertEqual(saved.content, "hello")

    def test_host_controls_playback_and_late_join_receives_canonical_state(self):
        room = self.create_room()
        joined = self.member_client.post("/api/v1/rooms/join", json={"code": room["code"]})
        self.assertEqual(joined.status_code, 200, joined.text)
        with self.owner_client.websocket_connect(f"/api/v1/ws/rooms/{room['id']}") as host:
            host.send_json(self.auth_frame(room["id"], self.owner_token))
            host.receive_json()
            host.receive_json()
            host.send_json(
                {
                    "type": "PLAY",
                    "roomId": room["id"],
                    "payload": {"position": 12.5, "sequence": 999},
                    "sentAt": 4,
                }
            )
            played = host.receive_json()
            self.assertEqual(played["type"], "PLAY")
            self.assertTrue(played["payload"]["playing"])
            self.assertEqual(played["payload"]["sequence"], 1)

        with self.member_client.websocket_connect(f"/api/v1/ws/rooms/{room['id']}") as member:
            member.send_json(self.auth_frame(room["id"], self.member_token))
            state = member.receive_json()
            member.receive_json()
            self.assertEqual(state["type"], "ROOM_STATE")
            self.assertTrue(state["payload"]["playing"])
            self.assertEqual(state["payload"]["sequence"], 1)
            self.assertGreaterEqual(state["payload"]["serverNow"], state["payload"]["updatedAt"])
            member.send_json(
                {
                    "type": "PAUSE",
                    "roomId": room["id"],
                    "payload": {"position": 13},
                    "sentAt": 5,
                }
            )
            paused = member.receive_json()
            self.assertEqual(paused["type"], "PAUSE")
            self.assertFalse(paused["payload"]["playing"])
            self.assertEqual(paused["payload"]["sequence"], 2)
            with patch.object(settings, "WATCH_ROOM_SHARED_CONTROLS", False):
                member.send_json({"type": "PLAY", "roomId": room["id"], "payload": {"position": 13}, "sentAt": 6})
                denied = member.receive_json()
                self.assertEqual(denied["type"], "ERROR")
                self.assertIn("host", denied["payload"]["message"].lower())

    def test_explicit_host_leave_transfers_to_oldest_connected_member(self):
        room = self.create_room()
        self.member_client.post("/api/v1/rooms/join", json={"code": room["code"]})
        with self.member_client.websocket_connect(f"/api/v1/ws/rooms/{room['id']}") as member:
            member.send_json(self.auth_frame(room["id"], self.member_token))
            member.receive_json()
            member.receive_json()
            with self.owner_client.websocket_connect(f"/api/v1/ws/rooms/{room['id']}") as host:
                host.send_json(self.auth_frame(room["id"], self.owner_token))
                host.receive_json()
                host.receive_json()
                member.receive_json()
                host.send_json(
                    {"type": "LEAVE", "roomId": room["id"], "payload": {}, "sentAt": 9}
                )
            changed = member.receive_json()
            self.assertEqual(changed["type"], "HOST_CHANGED")
            self.assertEqual(changed["payload"]["hostUserId"], joined_user_id(self.Session, "ws-member@test.local"))


def joined_user_id(session_factory, email):
    with session_factory() as db:
        return str(db.query(User).filter_by(email=email).one().id)


if __name__ == "__main__":
    unittest.main()
