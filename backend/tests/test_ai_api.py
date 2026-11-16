import unittest
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.ai.service import AnswerResult, Evidence, SummaryResult
from app.api.dependencies import get_ai_service
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import SubtitleTrack, TranscriptSegmentModel, User, Video


class StubAIService:
    async def summarize(self, _segments):
        return SummaryResult("Short summary", ["Topic"], ["keyword"])

    async def answer(self, _segments, _question):
        return AnswerResult("Grounded answer", [Evidence(1, 1.0, 2.0, "Evidence")])

    async def correct(self, _segments):
        return {1: "Corrected evidence."}


class AIAPITests(unittest.TestCase):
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
        app.dependency_overrides[get_ai_service] = StubAIService
        cls.client = TestClient(app)
        registration = cls.client.post(
            "/api/v1/auth/register",
            json={
                "email": "ai-owner@polyvoice.test",
                "password": "strong-password",
                "display_name": "AI Owner",
            },
        )
        cls.client.headers.update(
            {"Authorization": f"Bearer {registration.json()['access_token']}"}
        )
        with cls.Session() as db:
            user = db.query(User).filter_by(email="ai-owner@polyvoice.test").one()
            video = Video(
                id=uuid.uuid4(),
                user_id=user.id,
                title="AI Test",
                original_filename="ai.mp4",
                source_path="ai.mp4",
                source_language="en",
                detected_language="en",
                duration_seconds=3,
                file_size=1,
                status="completed",
                overall_progress=100,
            )
            db.add(video)
            db.flush()
            db.add(
                TranscriptSegmentModel(
                    video_id=video.id,
                    segment_index=1,
                    start_time=1,
                    end_time=2,
                    text="evidence",
                )
            )
            db.commit()
            cls.video_id = str(video.id)

    @classmethod
    def tearDownClass(cls):
        from app.core.config import settings
        from app.utils.storage_utils import remove_storage_tree
        remove_storage_tree(settings.STORAGE_ROOT / 'subtitles' / cls.video_id, settings.STORAGE_ROOT)
        app.dependency_overrides.clear()
        cls.engine.dispose()

    def test_summary_is_generated_persisted_and_retrievable(self):
        generated = self.client.post(f"/api/v1/videos/{self.video_id}/ai/summary")
        self.assertEqual(generated.status_code, 200, generated.text)
        self.assertEqual(generated.json()["summary"], "Short summary")
        fetched = self.client.get(f"/api/v1/videos/{self.video_id}/ai/summary")
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(fetched.json()["keywords"], ["keyword"])

    def test_correction_preserves_original_and_ask_returns_evidence(self):
        corrected = self.client.post(f"/api/v1/videos/{self.video_id}/ai/correct")
        self.assertEqual(corrected.status_code, 200, corrected.text)
        with self.Session() as db:
            segment = db.query(TranscriptSegmentModel).one()
            self.assertEqual(segment.text, "evidence")
            self.assertEqual(segment.corrected_text, "Corrected evidence.")
            track = db.query(SubtitleTrack).filter_by(video_id=uuid.UUID(self.video_id), is_original=True).one()
            from pathlib import Path
            self.assertIn('Corrected evidence.', Path(track.vtt_path).read_text(encoding='utf-8'))

        answer = self.client.post(
            f"/api/v1/videos/{self.video_id}/ai/ask",
            json={"question": "What is said?"},
        )
        self.assertEqual(answer.status_code, 200, answer.text)
        self.assertEqual(answer.json()["evidence"][0]["start_time"], 1.0)
        self.assertTrue(answer.json()["conversation_id"])

