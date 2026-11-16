import unittest
import uuid
import tempfile
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.core.config import settings
from app.main import app
from app.models import AudioTrack, RoomMember, Video, User, WatchRoom


class RoomAPITests(unittest.TestCase):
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
            json={"email": "owner@ws.test", "password": "strong-password", "display_name": "Owner"},
        ).json()
        cls.owner_token = owner["access_token"]
        cls.owner_client.headers.update({"Authorization": f"Bearer {cls.owner_token}"})
        cls.member_client = TestClient(app)
        member = cls.member_client.post(
            "/api/v1/auth/register",
            json={"email": "member@ws.test", "password": "strong-password", "display_name": "Member"},
        ).json()
        cls.member_token = member["access_token"]
        cls.member_client.headers.update({"Authorization": f"Bearer {cls.member_token}"})
        settings.STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
        cls.media_dir = tempfile.TemporaryDirectory(
            prefix="polyvoice-room-api-", dir=settings.STORAGE_ROOT
        )

    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.clear()
        cls.media_dir.cleanup()
        cls.engine.dispose()

    def create_playable_video(self, owner: User, *, title: str = "Shared") -> Video:
        path = Path(self.media_dir.name) / f"{uuid.uuid4()}.mp4"
        path.write_bytes(b"room-video")
        video = Video(
            id=uuid.uuid4(),
            user_id=owner.id,
            title=title,
            original_filename=path.name,
            source_path=str(path),
            status="completed",
        )
        video.audio_tracks.append(
            AudioTrack(
                language_code="en",
                is_original=True,
                video_path=str(path),
                status="ready",
            )
        )
        return video

    def test_create_join_and_persisted_history(self):
        with self.Session() as db:
            owner = db.query(User).filter_by(email="owner@ws.test").one()
            video = self.create_playable_video(owner)
            db.add(video)
            db.commit()
            video_id = str(video.id)
        created = self.owner_client.post(
            "/api/v1/rooms", json={"name": "Class room", "video_id": video_id}
        )
        self.assertEqual(created.status_code, 201, created.text)
        self.assertEqual(created.json()["name"], "Class room")
        self.assertEqual(created.json()["status"], "ACTIVE")
        self.assertEqual(len(created.json()["code"]), 6)
        self.assertEqual(created.json()["host_user_id"], created.json()["members"][0]["user_id"])
        code = created.json()["code"]
        room_id = created.json()["id"]
        joined = self.member_client.post("/api/v1/rooms/join", json={"code": code})
        self.assertEqual(joined.status_code, 200, joined.text)
        self.assertEqual(joined.json()["code"], code)

        with self.Session() as db:
            from app.models import WatchRoom
            from app.services.room_service import RoomService
            owner = db.query(User).filter_by(email="owner@ws.test").one()
            room = db.query(WatchRoom).filter_by(code=code).one()
            RoomService().add_message(db, room_id=room.id, user_id=owner.id, content="Hello room")
        history = self.member_client.get(f"/api/v1/rooms/{room_id}/messages")
        self.assertEqual(history.status_code, 200)
        self.assertEqual(history.json()[0]["message"], "Hello room")
        fetched = self.member_client.get(f"/api/v1/rooms/{room_id}")
        self.assertEqual(fetched.status_code, 200)
        members = self.member_client.get(f"/api/v1/rooms/{room_id}/members")
        self.assertEqual(members.status_code, 200)
        self.assertEqual(len(members.json()), 2)

    def test_member_can_fetch_only_the_selected_room_video(self):
        with self.Session() as db:
            owner = db.query(User).filter_by(email="owner@ws.test").one()
            video = self.create_playable_video(owner)
            db.add(video)
            db.commit()
            video_id = str(video.id)
        created = self.owner_client.post('/api/v1/rooms', json={"title": "Shared", "video_id": video_id})
        if created.status_code == 422:
            created = self.owner_client.post('/api/v1/rooms', json={"name": "Shared", "video_id": video_id})
        code = created.json()['code']
        room_id = created.json()['id']
        self.assertEqual(self.member_client.get(f'/api/v1/rooms/{room_id}/video').status_code, 403)
        self.member_client.post('/api/v1/rooms/join', json={"code": code})
        response = self.member_client.get(f'/api/v1/rooms/{room_id}/video')
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()['id'], video_id)
        self.assertEqual(self.member_client.get(f'/api/v1/videos/{video_id}/result').status_code, 404)

    def test_recent_messages_are_limited_to_50_and_leave_is_idempotent(self):
        with self.Session() as db:
            from app.models import WatchRoom
            from app.services.room_service import RoomService

            owner = db.query(User).filter_by(email="owner@ws.test").one()
            video = self.create_playable_video(owner, title="History")
            db.add(video)
            db.commit()
            room = RoomService().create(db, owner_id=owner.id, title="History", video_id=video.id)
            for index in range(55):
                RoomService().add_message(
                    db, room_id=room.id, user_id=owner.id, content=f"message-{index}"
                )
            room_id = str(room.id)
            code = room.code
        self.member_client.post("/api/v1/rooms/join", json={"code": code})
        history = self.member_client.get(f"/api/v1/rooms/{room_id}/messages")
        self.assertEqual(history.status_code, 200, history.text)
        self.assertEqual(len(history.json()), 50)
        self.assertIn("message-54", {item["message"] for item in history.json()})
        self.assertNotIn("message-0", {item["message"] for item in history.json()})
        self.assertEqual(self.member_client.post(f"/api/v1/rooms/{room_id}/leave").status_code, 204)
        self.assertEqual(self.member_client.post(f"/api/v1/rooms/{room_id}/leave").status_code, 204)

    def test_create_requires_owned_playable_video(self):
        with self.Session() as db:
            owner = db.query(User).filter_by(email="owner@ws.test").one()
            member = db.query(User).filter_by(email="member@ws.test").one()
            owned_by_other = self.create_playable_video(owner, title="Private")
            not_ready = Video(
                id=uuid.uuid4(),
                user_id=owner.id,
                title="Not ready",
                original_filename="pending.mp4",
                source_path="pending.mp4",
                status="processing",
            )
            db.add_all([owned_by_other, not_ready])
            db.commit()

        forbidden = self.member_client.post(
            "/api/v1/rooms",
            json={"name": "No access", "video_id": str(owned_by_other.id)},
        )
        self.assertEqual(forbidden.status_code, 404)
        unready = self.owner_client.post(
            "/api/v1/rooms",
            json={"name": "Too soon", "video_id": str(not_ready.id)},
        )
        self.assertEqual(unready.status_code, 409)

    def test_duplicate_join_does_not_duplicate_member_and_ended_room_conflicts(self):
        with self.Session() as db:
            owner = db.query(User).filter_by(email="owner@ws.test").one()
            video = self.create_playable_video(owner, title="Join contract")
            db.add(video)
            db.commit()
            video_id = str(video.id)
        created = self.owner_client.post(
            "/api/v1/rooms", json={"name": "Join contract", "video_id": video_id}
        ).json()
        first = self.member_client.post("/api/v1/rooms/join", json={"code": created["code"]})
        second = self.member_client.post("/api/v1/rooms/join", json={"code": created["code"]})
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        with self.Session() as db:
            member = db.query(User).filter_by(email="member@ws.test").one()
            room = db.get(WatchRoom, uuid.UUID(created["id"]))
            self.assertEqual(
                db.query(RoomMember).filter_by(room_id=room.id, user_id=member.id).count(),
                1,
            )
            room.status = "ENDED"
            db.commit()
        ended = self.member_client.post(
            "/api/v1/rooms/join", json={"code": created["code"]}
        )
        self.assertEqual(ended.status_code, 409)

    def test_non_member_cannot_end_a_room_via_leave_endpoint(self):
        with self.Session() as db:
            owner = db.query(User).filter_by(email="owner@ws.test").one()
            video = self.create_playable_video(owner, title="Protected leave")
            db.add(video)
            db.commit()
            video_id = str(video.id)
        created = self.owner_client.post(
            "/api/v1/rooms",
            json={"name": "Protected leave", "video_id": video_id},
        ).json()
        response = self.member_client.post(f"/api/v1/rooms/{created['id']}/leave")
        self.assertEqual(response.status_code, 403)
        with self.Session() as db:
            room = db.get(WatchRoom, uuid.UUID(created["id"]))
            self.assertEqual(room.status, "ACTIVE")

