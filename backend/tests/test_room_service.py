import unittest
import uuid

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models import RoomMember, User
from app.services.room_service import RoomService


class RoomServiceTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)
        with self.Session() as db:
            self.owner = User(email="owner@room.test", display_name="Owner", password_hash="x")
            self.member = User(email="member@room.test", display_name="Member", password_hash="x")
            db.add_all([self.owner, self.member])
            db.commit()

    def tearDown(self):
        self.engine.dispose()

    def test_create_join_chat_and_authoritative_playback(self):
        with self.Session() as db:
            service = RoomService()
            room = service.create(db, owner_id=self.owner.id, title="Study room")
            self.assertEqual(len(room.code), 6)
            self.assertEqual(room.status, "ACTIVE")
            joined = service.join(db, code=room.code, user_id=self.member.id)
            self.assertTrue(joined.is_online)

            message = service.add_message(
                db, room_id=room.id, user_id=self.member.id, content="Hello"
            )
            self.assertEqual(message.content, "Hello")

            state = service.update_playback(
                db,
                room_id=room.id,
                actor_id=self.owner.id,
                action="PLAY",
                position=12.5,
                sequence=3,
            )
            self.assertTrue(state["playing"])
            self.assertEqual(state["sequence"], 3)

    def test_host_transfer_uses_oldest_active_member_and_empty_room_ends(self):
        third = User(email="third@room.test", display_name="Third", password_hash="x")
        with self.Session() as db:
            db.add(third)
            db.commit()
            service = RoomService()
            room = service.create(db, owner_id=self.owner.id, title="Lifecycle")
            service.join(db, code=room.code, user_id=self.member.id)
            service.join(db, code=room.code, user_id=third.id)

            next_host = service.leave_and_reassign(
                db,
                room_id=room.id,
                user_id=self.owner.id,
                connected_user_ids={self.member.id, third.id},
            )
            self.assertEqual(next_host, self.member.id)
            self.assertEqual(room.owner_id, self.member.id)
            self.assertEqual(room.status, "ACTIVE")

            service.leave_and_reassign(
                db,
                room_id=room.id,
                user_id=self.member.id,
                connected_user_ids=set(),
            )
            db.refresh(room)
            self.assertEqual(room.status, "ENDED")
            self.assertIsNotNone(room.ended_at)

    def test_chat_rejects_messages_over_500_characters(self):
        with self.Session() as db:
            service = RoomService()
            room = service.create(db, owner_id=self.owner.id, title="Chat")
            with self.assertRaisesRegex(ValueError, "500"):
                service.add_message(
                    db,
                    room_id=room.id,
                    user_id=self.owner.id,
                    content="x" * 501,
                )

    def test_non_member_cannot_chat_and_stale_sequence_is_ignored(self):
        outsider = User(email="outsider@room.test", display_name="Out", password_hash="x")
        with self.Session() as db:
            db.add(outsider)
            db.commit()
            service = RoomService()
            room = service.create(db, owner_id=self.owner.id, title="Private")
            with self.assertRaises(PermissionError):
                service.add_message(db, room_id=room.id, user_id=outsider.id, content="No")
            service.update_playback(
                db, room_id=room.id, actor_id=self.owner.id,
                action="SEEK", position=20, sequence=4,
            )
            with self.assertRaisesRegex(ValueError, "stale"):
                service.update_playback(
                    db, room_id=room.id, actor_id=self.owner.id,
                    action="PLAY", position=21, sequence=4,
                )

    def test_duplicate_join_reactivates_one_membership_and_ended_room_rejects_join(self):
        with self.Session() as db:
            service = RoomService()
            room = service.create(db, owner_id=self.owner.id, title="Join once")
            first = service.join(db, code=room.code, user_id=self.member.id)
            second = service.join(db, code=room.code, user_id=self.member.id)
            self.assertEqual(first.id, second.id)
            self.assertEqual(
                db.query(RoomMember).filter_by(
                    room_id=room.id, user_id=self.member.id
                ).count(),
                1,
            )
            room.status = "ENDED"
            db.commit()
            with self.assertRaisesRegex(RuntimeError, "ended"):
                service.join(db, code=room.code, user_id=self.member.id)

    def test_canonical_playback_state_does_not_carry_legacy_shared_subtitles(self):
        from app.models import Video, SubtitleTrack
        with self.Session() as db:
            video = Video(user_id=self.owner.id, title='Subtitles', original_filename='x.mp4',
                source_path='x.mp4', source_language='en', file_size=1)
            video.subtitle_tracks.append(SubtitleTrack(language_code='en', is_original=True,
                srt_path='en.srt', vtt_path='en.vtt', status='ready'))
            db.add(video); db.commit()
            service = RoomService()
            room = service.create(db, owner_id=self.owner.id, title='Dual', video_id=video.id)
            service.join(db, code=room.code, user_id=self.member.id)
            with self.assertRaises(PermissionError):
                service.select_subtitle(db, room_id=room.id, actor_id=self.member.id, language_code='en', slot='primary')
            with self.assertRaises(ValueError):
                service.select_subtitle(db, room_id=room.id, actor_id=self.owner.id, language_code='xx', slot='primary')
            service.select_subtitle(db, room_id=room.id, actor_id=self.owner.id, language_code='en', slot='primary')
            service.update_playback(db, room_id=room.id, actor_id=self.owner.id, action='PLAY', position=3)
            db.expire_all()
            state = service.get_by_code(db, room.code).playback_state
            self.assertNotIn('primaryLanguageCode', state)
            self.assertEqual(set(state), {'playing', 'position', 'sequence', 'updatedAt'})

