import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from app.core.config import settings


class WatchRoomMigrationTests(unittest.TestCase):
    def test_upgrade_preserves_legacy_room_member_and_chat_rows(self):
        with tempfile.TemporaryDirectory(prefix="polyvoice-room-migration-") as directory:
            database_path = Path(directory) / "migration.sqlite3"
            database_url = f"sqlite:///{database_path.as_posix()}"
            engine = create_engine(database_url)
            try:
                with engine.begin() as connection:
                    connection.execute(text("""
                    CREATE TABLE watch_rooms (
                        id VARCHAR(36) PRIMARY KEY,
                        code VARCHAR(8) NOT NULL,
                        owner_id VARCHAR(36) NOT NULL,
                        video_id VARCHAR(36),
                        title VARCHAR(255) NOT NULL,
                        status VARCHAR(32) NOT NULL,
                        playback_state JSON NOT NULL,
                        created_at DATETIME NOT NULL
                    )
                    """))
                    connection.execute(text("""
                    CREATE TABLE room_members (
                        id VARCHAR(36) PRIMARY KEY,
                        room_id VARCHAR(36) NOT NULL,
                        user_id VARCHAR(36) NOT NULL,
                        role VARCHAR(16) NOT NULL,
                        is_online BOOLEAN NOT NULL,
                        joined_at DATETIME NOT NULL,
                        left_at DATETIME
                    )
                    """))
                    connection.execute(text("""
                    CREATE TABLE chat_messages (
                        id VARCHAR(36) PRIMARY KEY,
                        room_id VARCHAR(36) NOT NULL,
                        user_id VARCHAR(36) NOT NULL,
                        content TEXT NOT NULL,
                        shared_subtitle JSON,
                        created_at DATETIME NOT NULL
                    )
                    """))
                    connection.execute(text("""
                    INSERT INTO watch_rooms VALUES (
                        'room-1','ABCDEF12','user-1',NULL,'Legacy','active','{}','2026-10-01'
                    )
                    """))
                    connection.execute(text("""
                    INSERT INTO room_members VALUES (
                        'member-1','room-1','user-1','host',1,'2026-10-01',NULL
                    )
                    """))
                    connection.execute(text("""
                    INSERT INTO chat_messages VALUES (
                        'message-1','room-1','user-1','hello',NULL,'2026-10-01'
                    )
                    """))

                config = Config("alembic.ini")
                with patch.object(settings, "DATABASE_URL", database_url):
                    command.stamp(config, "d4e9b2a7c1f6")
                    command.upgrade(config, "head")

                columns = {
                    item["name"] for item in inspect(engine).get_columns("watch_rooms")
                }
                member_columns = {
                    item["name"] for item in inspect(engine).get_columns("room_members")
                }
                with engine.connect() as connection:
                    room = connection.execute(
                        text("SELECT status, ended_at FROM watch_rooms WHERE id='room-1'")
                    ).one()
                    member_count = connection.scalar(text("SELECT COUNT(*) FROM room_members"))
                    message_count = connection.scalar(text("SELECT COUNT(*) FROM chat_messages"))

                self.assertIn("ended_at", columns)
                self.assertIn("last_seen_at", member_columns)
                self.assertEqual(room.status, "ACTIVE")
                self.assertIsNone(room.ended_at)
                self.assertEqual(member_count, 1)
                self.assertEqual(message_count, 1)

                with patch.object(settings, "DATABASE_URL", database_url):
                    command.downgrade(config, "d4e9b2a7c1f6")
                    command.upgrade(config, "head")

                with engine.connect() as connection:
                    room_after_cycle = connection.execute(
                        text("SELECT status, ended_at FROM watch_rooms WHERE id='room-1'")
                    ).one()
                    counts_after_cycle = connection.execute(
                        text(
                            "SELECT "
                            "(SELECT COUNT(*) FROM room_members), "
                            "(SELECT COUNT(*) FROM chat_messages)"
                        )
                    ).one()
                self.assertEqual(room_after_cycle.status, "ACTIVE")
                self.assertIsNone(room_after_cycle.ended_at)
                self.assertEqual(tuple(counts_after_cycle), (1, 1))
            finally:
                engine.dispose()


if __name__ == "__main__":
    unittest.main()
