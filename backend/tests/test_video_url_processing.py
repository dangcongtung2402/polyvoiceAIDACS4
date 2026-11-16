import asyncio
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.db.base import Base
from app.models import ProcessingJob, Video, VideoTargetLanguage
from app.repositories import VideoRepository
from app.application.video.processing_service import ProcessingService
from app.services.video_source import AcquiredMedia, SourceMetadata


class RecordingPipeline:
    def __init__(self):
        self.calls = []

    async def process(self, **kwargs):
        self.calls.append(kwargs["video_id"])


class RecordingSourceService:
    def __init__(self, root):
        self.root = root
        self.calls = []

    async def acquire_url(self, source_type, url, destination, progress=None):
        self.calls.append((source_type, url))
        destination.mkdir(parents=True, exist_ok=True)
        path = destination / "source.mp4"
        path.write_bytes(b"downloaded")
        if progress:
            from app.services.video_source import SourceProgress

            progress(SourceProgress(50, 100))
        return AcquiredMedia(
            path=path,
            size=path.stat().st_size,
            metadata=SourceMetadata(
                source_type="youtube",
                source_platform="YouTube",
                canonical_url=url,
                provider_id="dQw4w9WgXcQ",
                title="URL video",
                duration_seconds=10,
                thumbnail_url=None,
                has_video=True,
                has_audio=True,
            ),
        )


class AttachingVideoService:
    def __init__(self):
        self.calls = 0

    async def attach_acquired_media(self, *, db, video, acquired):
        self.calls += 1
        video.source_path = str(acquired.path)
        video.file_size = acquired.size
        db.commit()
        return video


class VideoUrlProcessingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)
        self.pipeline = RecordingPipeline()
        self.source_service = RecordingSourceService(self.root)
        self.video_service = AttachingVideoService()
        self.service = ProcessingService(
            self.pipeline,
            Settings(_env_file=None, STORAGE_ROOT=self.root),
            source_service=self.source_service,
            video_service=self.video_service,
            session_factory=self.Session,
        )

    def tearDown(self):
        self.engine.dispose()
        self.temp.cleanup()

    def _create(self, *, source_type="youtube", source_path=""):
        with self.Session() as db:
            video = Video(
                title="URL process",
                original_filename="pending",
                source_path=source_path,
                source_type=source_type,
                source_url=(
                    "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
                    if source_type == "youtube"
                    else None
                ),
                source_platform="YouTube" if source_type == "youtube" else "Tệp tải lên",
                source_language="en",
                duration_seconds=10,
                file_size=0,
                status="queued",
                overall_progress=1,
            )
            video.target_languages.append(
                VideoTargetLanguage(
                    target_language="vi",
                    voice_provider="azure-speech",
                    voice_id="vi-Test",
                    voice_display_name="Test",
                    speech_rate=0,
                    generate_subtitle=True,
                )
            )
            video.processing_jobs.append(ProcessingJob(status="queued", progress=1))
            db.add(video)
            db.commit()
            return video.id

    def test_url_source_is_acquired_once_before_shared_pipeline(self):
        video_id = self._create()
        asyncio.run(self.service.run(video_id))
        self.assertEqual(len(self.source_service.calls), 1)
        self.assertEqual(self.video_service.calls, 1)
        self.assertEqual(self.pipeline.calls, [video_id])
        with self.Session() as db:
            video = VideoRepository(db).get(video_id)
            self.assertTrue(Path(video.source_path).is_file())

        asyncio.run(self.service.run(video_id))
        self.assertEqual(len(self.source_service.calls), 1)

    def test_uploaded_source_never_calls_url_acquirer(self):
        local = self.root / "upload.mp4"
        local.write_bytes(b"upload")
        video_id = self._create(source_type="upload", source_path=str(local))
        asyncio.run(self.service.run(video_id))
        self.assertEqual(self.source_service.calls, [])
        self.assertEqual(self.pipeline.calls, [video_id])


if __name__ == "__main__":
    unittest.main()
