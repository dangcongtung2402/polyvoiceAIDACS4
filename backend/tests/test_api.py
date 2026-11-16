import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_processing_service, get_video_service
from app.core.config import Settings, settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.repositories import ProcessingRepository, VideoRepository
from app.services.media import FFmpegService, FileService
from app.application.video.processing_service import ProcessingService
from app.services.tts import Voice
from app.application.video.video_service import VideoService


class FakeVoiceService:
    async def resolve_voice(self, language_code, voice_id):
        return Voice(
            id=voice_id or f"{language_code}-TestNeural",
            language_code=language_code,
            locale=f"{language_code}-{language_code.upper()}",
            display_name=f"Test {language_code.upper()}",
            gender="Female",
            recommended=True,
        )


class FakeProcessingService:
    def queue(self, db, video_id):
        video = VideoRepository(db).get(video_id)
        if video is None:
            raise LookupError("Video not found")
        if video.status in {"queued", "processing"}:
            raise RuntimeError("Video is already being processed")
        ProcessingRepository(db).update_video(
            video,
            status="queued",
            progress=5,
            current_step="Đang chờ xử lý",
        )
        db.commit()

    async def run(self, _video_id):
        return None

    status_response = staticmethod(ProcessingService.status_response)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg is required")
class VideoApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.storage_context = tempfile.TemporaryDirectory(
            dir=settings.STORAGE_ROOT,
            prefix="api-test-",
        )
        cls.storage_root = Path(cls.storage_context.name)
        cls.database_engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(cls.database_engine)
        cls.Session = sessionmaker(bind=cls.database_engine, expire_on_commit=False)
        cls.test_settings = Settings(
            _env_file=None,
            STORAGE_ROOT=cls.storage_root,
            FFMPEG_PATH=shutil.which("ffmpeg") or "ffmpeg",
            FFPROBE_PATH=shutil.which("ffprobe") or "ffprobe",
        )
        cls.video_service = VideoService(
            settings=cls.test_settings,
            files=FileService(cls.test_settings),
            ffmpeg=FFmpegService(cls.test_settings),
            voices=FakeVoiceService(),
        )

        def override_db():
            with cls.Session() as db:
                yield db

        app.dependency_overrides[get_db] = override_db
        app.dependency_overrides[get_video_service] = lambda: cls.video_service
        app.dependency_overrides[get_processing_service] = FakeProcessingService
        cls.client = TestClient(app)
        registration = cls.client.post(
            "/api/v1/auth/register",
            json={
                "email": "owner@polyvoice.test",
                "password": "strong-password",
                "display_name": "Test Owner",
            },
        )
        assert registration.status_code == 201, registration.text
        cls.access_token = registration.json()["access_token"]
        cls.client.headers.update(
            {"Authorization": f"Bearer {cls.access_token}"}
        )
        cls.sample_path = cls.storage_root / "sample.mp4"
        subprocess.run(
            [
                shutil.which("ffmpeg") or "ffmpeg",
                "-y",
                "-f",
                "lavfi",
                "-i",
                "color=c=blue:s=320x240:d=1",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440:duration=1",
                "-shortest",
                "-c:v",
                "libx264",
                "-c:a",
                "aac",
                str(cls.sample_path),
            ],
            check=True,
            capture_output=True,
        )

    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.clear()
        cls.database_engine.dispose()
        cls.storage_context.cleanup()

    def test_health_checks_local_dependencies(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["database"]["status"], "connected")
        self.assertEqual(body["ffmpeg"]["status"], "available")
        self.assertEqual(body["ffprobe"]["status"], "available")

    def test_authentication_and_current_account(self):
        unauthorized = TestClient(app).get("/api/v1/videos")
        self.assertEqual(unauthorized.status_code, 401)

        login = self.client.post(
            "/api/v1/auth/login",
            json={
                "email": "owner@polyvoice.test",
                "password": "strong-password",
            },
        )
        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.json()["user"]["display_name"], "Test Owner")
        current = self.client.get("/api/v1/auth/me")
        self.assertEqual(current.status_code, 200)
        self.assertEqual(current.json()["email"], "owner@polyvoice.test")

    def test_upload_validation_rejects_bad_mime(self):
        response = self.client.post(
            "/api/v1/videos",
            files={"file": ("bad.mp4", b"not video", "text/plain")},
            data={
                "title": "Bad",
                "source_language": "en",
                "targets": '[{"language_code":"ja"}]',
            },
        )
        self.assertEqual(response.status_code, 422)
        self.assertIn("MIME", response.json()["detail"])

    def test_language_validation_rejects_unknown_code(self):
        response = self.client.post(
            "/api/v1/videos",
            files={"file": ("sample.mp4", self.sample_path.read_bytes(), "video/mp4")},
            data={
                "title": "Invalid language",
                "source_language": "xx",
                "targets": '[{"language_code":"ja"}]',
            },
        )
        self.assertEqual(response.status_code, 422)
        self.assertIn("Unsupported language", response.json()["detail"])

    def test_create_list_process_status_detail_and_result(self):
        create_response = self.client.post(
            "/api/v1/videos",
            files={"file": ("sample.mp4", self.sample_path.read_bytes(), "video/mp4")},
            data={
                "title": "Hoi An API Test",
                "source_language": "en",
                "targets": (
                    '[{"language_code":"ja","voice_id":null,'
                    '"speech_rate":10,"generate_subtitle":true}]'
                ),
                "generate_subtitles": "true",
            },
        )
        self.assertEqual(create_response.status_code, 201, create_response.text)
        created = create_response.json()
        video_id = created["id"]
        self.assertGreater(created["duration_seconds"], 0)
        self.assertGreater(created["file_size"], 0)
        self.assertTrue(created["thumbnail_url"])
        self.assertEqual(created["targets"][0]["voice_id"], "ja-TestNeural")

        self.assertEqual(created["status"], "uploaded")

        listing = self.client.get("/api/v1/videos?search=hoi&status=uploaded")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(len(listing.json()), 1)

        detail = self.client.get(f"/api/v1/videos/{video_id}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["codec"], "h264")

        start = self.client.post(f"/api/v1/videos/{video_id}/process")
        self.assertEqual(start.status_code, 202)
        duplicate_start = self.client.post(f"/api/v1/videos/{video_id}/process")
        self.assertEqual(duplicate_start.status_code, 409)

        processing = self.client.get(f"/api/v1/videos/{video_id}/processing")
        self.assertEqual(processing.status_code, 200)
        self.assertEqual(processing.json()["status"], "queued")
        self.assertEqual(len(processing.json()["languages"]), 1)

        result = self.client.get(f"/api/v1/videos/{video_id}/result")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["title"], "Hoi An API Test")
        self.assertEqual(len(result.json()["audio_tracks"]), 1)
        self.assertTrue(result.json()["audio_tracks"][0]["is_original"])

        deleted = self.client.delete(f"/api/v1/videos/{video_id}")
        self.assertEqual(deleted.status_code, 409)

    def test_language_and_target_validation(self):
        cases = [
            ("en", '[{"language_code":"en"}]', "must differ"),
            (
                "en",
                '[{"language_code":"ja"},{"language_code":"ja"}]',
                "only be selected once",
            ),
            (
                "en",
                '[{"language_code":"ja"},{"language_code":"fr"}]',
                "Only one target language",
            ),
            ("auto", "[]", "At least one target"),
            ("ja", '[{"language_code":"xx"}]', "Unsupported language"),
        ]
        for source, targets, expected in cases:
            with self.subTest(source=source, targets=targets):
                response = self.client.post(
                    "/api/v1/videos",
                    files={
                        "file": (
                            "sample.mp4",
                            self.sample_path.read_bytes(),
                            "video/mp4",
                        )
                    },
                    data={
                        "title": "Language validation",
                        "source_language": source,
                        "targets": targets,
                    },
                )
                self.assertEqual(response.status_code, 422)
                self.assertIn(expected, response.json()["detail"])

    def test_invalid_status_filter_is_rejected(self):
        response = self.client.get("/api/v1/videos?status=unknown")
        self.assertEqual(response.status_code, 422)

    def test_delete_uploaded_video_removes_record_and_files(self):
        created = self.client.post(
            "/api/v1/videos",
            files={"file": ("sample.mp4", self.sample_path.read_bytes(), "video/mp4")},
            data={
                "title": "Delete me",
                "source_language": "en",
                "targets": '[{"language_code":"vi","generate_subtitle":false}]',
                "generate_subtitles": "false",
            },
        )
        self.assertEqual(created.status_code, 201, created.text)
        video_id = created.json()["id"]
        self.assertFalse(created.json()["targets"][0]["generate_subtitle"])
        self.assertTrue((self.storage_root / "videos" / video_id).is_dir())

        deleted = self.client.delete(f"/api/v1/videos/{video_id}")
        self.assertEqual(deleted.status_code, 200, deleted.text)
        self.assertTrue(deleted.json()["deleted"])
        self.assertGreater(deleted.json()["freed_bytes"], 0)
        self.assertFalse((self.storage_root / "videos" / video_id).exists())
        self.assertEqual(self.client.get(f"/api/v1/videos/{video_id}").status_code, 404)

    def test_corrupt_video_is_rejected_and_cleaned(self):
        before = set((self.storage_root / "videos").glob("*"))
        response = self.client.post(
            "/api/v1/videos",
            files={"file": ("corrupt.mp4", b"not-a-video", "video/mp4")},
            data={
                "title": "Corrupt",
                "source_language": "auto",
                "targets": '[{"language_code":"en"}]',
            },
        )
        self.assertEqual(response.status_code, 422)
        self.assertIn("valid video", response.json()["detail"])
        after = set((self.storage_root / "videos").glob("*"))
        self.assertEqual(before, after)
