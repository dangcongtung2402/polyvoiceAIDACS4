import unittest
import asyncio
import tempfile
import uuid
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient

from app.db.base import Base
from app.models import Video
from app.models import User
from app.core.config import Settings
from app.schemas.dubbing import TargetLanguageRequest
from app.schemas.video import (
    ProcessingStatusResponse,
    VideoCreatedResponse,
    VideoDetailResponse,
    VideoListItemResponse,
    VideoResultResponse,
)
from app.services.media.file_service import FileService
from app.services.media.ffmpeg_service import MediaValidation, VideoMetadata
from app.services.tts import Voice
from app.application.video.video_service import VideoService
from app.services.video_source import AcquiredMedia, SourceMetadata
from app.api.dependencies import get_video_service, get_video_source_service
from app.db.session import get_db
from app.main import app


class _FakeVideoSourceService:
    def __init__(self, metadata):
        self.metadata = metadata
        self.analyze_calls = []

    async def analyze(self, url):
        self.analyze_calls.append(url)
        return self.metadata


class _FakeVoiceService:
    async def resolve_voice(self, language_code, voice_id):
        return Voice(
            id=voice_id or f"{language_code}-Voice",
            language_code=language_code,
            locale=f"{language_code}-TEST",
            display_name=f"Test {language_code}",
            gender="Female",
            recommended=True,
        )


class _FakeFFmpeg:
    async def validate_media_file(self, path, *, require_video, require_audio):
        assert path.is_file() and require_video and require_audio
        return MediaValidation(12.0, True, True, "h264", "aac")

    async def video_metadata(self, _path):
        return VideoMetadata(12.0, 1280, 720, "h264", 30.0)

    async def generate_thumbnail(self, _video_path, output_path, at_seconds=1.0):
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"thumbnail")
        return output_path


class VideoSourceMetadataTests(unittest.TestCase):
    def test_existing_video_defaults_to_upload(self):
        engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            video = Video(
                title="Legacy upload",
                original_filename="legacy.mp4",
                source_path="C:/media/legacy.mp4",
            )
            db.add(video)
            db.flush()
            self.assertEqual(video.source_type, "upload")
            self.assertIsNone(video.source_url)
            self.assertIsNone(video.source_platform)
        engine.dispose()

    def test_url_video_source_metadata_round_trips(self):
        engine = create_engine("sqlite+pysqlite:///:memory:")
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            video = Video(
                title="Public video",
                original_filename="youtube-pending",
                source_path="",
                source_type="youtube",
                source_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                source_platform="YouTube",
            )
            db.add(video)
            db.commit()
            loaded = db.get(Video, video.id)
            self.assertEqual(loaded.source_type, "youtube")
            self.assertEqual(loaded.source_platform, "YouTube")
            self.assertEqual(
                loaded.source_url,
                "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            )
        engine.dispose()

    def test_public_responses_include_safe_source_metadata_only(self):
        response_models = (
            VideoCreatedResponse,
            VideoListItemResponse,
            VideoDetailResponse,
            ProcessingStatusResponse,
            VideoResultResponse,
        )
        for response_model in response_models:
            with self.subTest(response_model=response_model.__name__):
                fields = response_model.model_fields
                self.assertIn("source_type", fields)
                self.assertIn("source_platform", fields)
                self.assertNotIn("source_path", fields)
                self.assertNotIn("source_url", fields)


class UrlVideoFinalizationTests(unittest.TestCase):
    def test_register_then_attach_uses_one_validated_local_media_boundary(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            engine = create_engine("sqlite+pysqlite:///:memory:")
            Base.metadata.create_all(engine)
            settings = Settings(_env_file=None, STORAGE_ROOT=root)
            service = VideoService(
                settings=settings,
                files=FileService(settings),
                ffmpeg=_FakeFFmpeg(),
                voices=_FakeVoiceService(),
            )
            metadata = SourceMetadata(
                source_type="youtube",
                source_platform="YouTube",
                canonical_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                provider_id="dQw4w9WgXcQ",
                title="Public video",
                duration_seconds=12.0,
                thumbnail_url=None,
                has_video=True,
                has_audio=True,
                filesize_approx=100,
            )
            with Session(engine, expire_on_commit=False) as db:
                user = User(
                    id=uuid.uuid4(),
                    email="url-owner@example.test",
                    password_hash="hash",
                    display_name="URL Owner",
                )
                db.add(user)
                db.commit()
                video = asyncio.run(
                    service.register_url_video(
                        db=db,
                        metadata=metadata,
                        title="Public video",
                        source_language="en",
                        targets=[TargetLanguageRequest(language_code="vi")],
                        user=user,
                    )
                )
                self.assertEqual(video.source_type, "youtube")
                self.assertEqual(video.source_platform, "YouTube")
                self.assertEqual(video.source_url, metadata.canonical_url)
                self.assertEqual(video.source_path, "")
                self.assertEqual(video.audio_tracks, [])
                self.assertEqual(len(video.target_languages), 1)
                self.assertEqual(len(video.processing_jobs), 1)

                local_file = root / "videos" / str(video.id) / "source.mp4"
                local_file.parent.mkdir(parents=True)
                local_file.write_bytes(b"video-data")
                acquired = AcquiredMedia(local_file, local_file.stat().st_size, metadata)
                attached = asyncio.run(
                    service.attach_acquired_media(db=db, video=video, acquired=acquired)
                )
                self.assertEqual(attached.source_path, str(local_file))
                self.assertEqual(attached.duration_seconds, 12.0)
                self.assertEqual(attached.width, 1280)
                self.assertEqual(len(attached.audio_tracks), 1)
                self.assertTrue(attached.audio_tracks[0].is_original)
            engine.dispose()


class VideoUrlApiContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(cls.engine)
        cls.Session = sessionmaker(bind=cls.engine, expire_on_commit=False)
        cls.settings = Settings(_env_file=None, STORAGE_ROOT=cls.root)
        cls.video_service = VideoService(
            settings=cls.settings,
            files=FileService(cls.settings),
            ffmpeg=_FakeFFmpeg(),
            voices=_FakeVoiceService(),
        )
        cls.metadata = SourceMetadata(
            source_type="youtube",
            source_platform="YouTube",
            canonical_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            provider_id="dQw4w9WgXcQ",
            title="Analyzed title",
            duration_seconds=42,
            thumbnail_url="https://i.ytimg.com/example.jpg",
            has_video=True,
            has_audio=True,
            filesize_approx=1234,
        )
        cls.source_service = _FakeVideoSourceService(cls.metadata)

        def override_db():
            with cls.Session() as db:
                yield db

        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[get_video_service] = lambda: cls.video_service
        app.dependency_overrides[get_video_source_service] = lambda: cls.source_service
        cls.client = TestClient(app)
        registration = cls.client.post(
            "/api/v1/auth/register",
            json={
                "email": "url-api@example.test",
                "password": "strong-password",
                "display_name": "URL API",
            },
        )
        assert registration.status_code == 201, registration.text
        cls.token = registration.json()["access_token"]
        cls.auth = {"Authorization": f"Bearer {cls.token}"}

    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.clear()
        cls.engine.dispose()
        cls.temp.cleanup()

    def test_analyze_requires_auth_and_has_no_database_side_effects(self):
        payload = {"url": "https://youtu.be/dQw4w9WgXcQ"}
        self.assertEqual(
            self.client.post("/api/v1/videos/url/analyze", json=payload).status_code,
            401,
        )
        with self.Session() as db:
            before = db.query(Video).count()
        response = self.client.post(
            "/api/v1/videos/url/analyze", json=payload, headers=self.auth
        )
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["source_type"], "youtube")
        self.assertEqual(body["source_url"], self.metadata.canonical_url)
        self.assertEqual(body["title"], "Analyzed title")
        self.assertTrue(body["available"])
        with self.Session() as db:
            self.assertEqual(db.query(Video).count(), before)

    def test_register_requires_rights_and_persists_source(self):
        payload = {
            "url": "https://youtu.be/dQw4w9WgXcQ",
            "title": "My YouTube video",
            "source_language": "en",
            "targets": [{"language_code": "vi"}],
            "generate_subtitles": True,
            "rights_confirmed": False,
        }
        rejected = self.client.post(
            "/api/v1/videos/url", json=payload, headers=self.auth
        )
        self.assertEqual(rejected.status_code, 422)
        payload["rights_confirmed"] = True
        created = self.client.post(
            "/api/v1/videos/url", json=payload, headers=self.auth
        )
        self.assertEqual(created.status_code, 201, created.text)
        self.assertEqual(created.json()["source_type"], "youtube")
        video_id = created.json()["id"]
        detail = self.client.get(
            f"/api/v1/videos/{video_id}", headers=self.auth
        )
        self.assertEqual(detail.status_code, 200, detail.text)
        self.assertEqual(detail.json()["source_platform"], "YouTube")
        self.assertNotIn("source_path", detail.json())
        self.assertNotIn("source_url", detail.json())


if __name__ == "__main__":
    unittest.main()
