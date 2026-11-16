import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.core.config import Settings
from app.core.exceptions import ServiceConfigurationError
from app.models import ProcessingJob, Video, VideoTargetLanguage
from app.repositories import ProcessingRepository, VideoRepository
from app.application.video.processing_service import ProcessingService


class NoopPipeline:
    async def process(self, **_kwargs):
        return None


class ProcessingServiceTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)
        self.service = ProcessingService(
            NoopPipeline(),
            Settings(
                _env_file=None,
                AZURE_TRANSLATOR_KEY="test-key",
                AZURE_TRANSLATOR_REGION="test-region",
                AZURE_SPEECH_KEY="test-key",
                AZURE_SPEECH_REGION="test-region",
            ),
        )

    def tearDown(self):
        self.engine.dispose()

    def create_video(self, db):
        video = Video(
            title="Queue test",
            original_filename="source.mp4",
            source_path="source.mp4",
            source_language="en",
            duration_seconds=10,
            file_size=100,
            status="uploaded",
            overall_progress=5,
        )
        video.target_languages.append(
            VideoTargetLanguage(
                target_language="ja",
                voice_provider="azure-speech",
                voice_id="ja-TestNeural",
                voice_display_name="Test",
                speech_rate=0,
                generate_subtitle=True,
            )
        )
        video.processing_jobs.append(ProcessingJob(status="pending", progress=0))
        db.add(video)
        db.commit()
        return video

    def test_double_queue_is_rejected_and_failed_retry_creates_history(self):
        with self.Session() as db:
            video = self.create_video(db)
            self.service.queue(db, video.id)
            with self.assertRaisesRegex(RuntimeError, "already being processed"):
                self.service.queue(db, video.id)

            current = VideoRepository(db).get(video.id)
            ProcessingRepository(db).update_video(
                current,
                status="failed",
                progress=40,
                current_step="Failed",
                error_message="provider failed",
            )
            db.commit()

            self.service.queue(db, video.id)
            retried = VideoRepository(db).get(video.id)
            self.assertEqual(retried.status, "queued")
            self.assertEqual(retried.overall_progress, 5)
            self.assertEqual(len(retried.processing_jobs), 2)
            self.assertEqual(
                [job.status for job in retried.processing_jobs],
                ["failed", "queued"],
            )

    def test_completed_video_cannot_be_queued_again(self):
        with self.Session() as db:
            video = self.create_video(db)
            ProcessingRepository(db).update_video(
                video,
                status="completed",
                progress=100,
                current_step="Completed",
            )
            db.commit()
            with self.assertRaisesRegex(RuntimeError, "already completed"):
                self.service.queue(db, video.id)

    def test_partially_completed_video_can_retry_failed_target(self):
        with self.Session() as db:
            video = self.create_video(db)
            ProcessingRepository(db).update_video(
                video,
                status="partially_completed",
                progress=100,
                current_step="Partial",
            )
            db.commit()

            self.service.queue(db, video.id)

            self.assertEqual(video.status, "queued")
            self.assertEqual(video.target_languages[0].status, "pending")

    def test_processing_step_progress_is_relative_to_its_stage(self):
        with self.Session() as db:
            video = self.create_video(db)
            video.status = "processing"
            video.overall_progress = 15
            db.commit()

            response = self.service.status_response(video)

            transcribe = next(
                step for step in response.common_steps if step.key == "transcribe"
            )
            source_subtitle = next(
                step
                for step in response.common_steps
                if step.key == "source_subtitle"
            )
            self.assertEqual(transcribe.progress, 0)
            self.assertEqual(source_subtitle.progress, 0)

    def test_missing_cloud_configuration_is_rejected_before_queueing(self):
        service = ProcessingService(
            NoopPipeline(),
            Settings(
                _env_file=None,
                AZURE_TRANSLATOR_KEY="",
                AZURE_TRANSLATOR_REGION="",
                AZURE_SPEECH_KEY="",
                AZURE_SPEECH_REGION="",
            ),
        )
        with self.Session() as db:
            video = self.create_video(db)
            with self.assertRaisesRegex(
                ServiceConfigurationError,
                "AZURE_TRANSLATOR_KEY.*AZURE_SPEECH_KEY",
            ):
                service.queue(db, video.id)
            db.refresh(video)
            self.assertEqual(video.status, "uploaded")
