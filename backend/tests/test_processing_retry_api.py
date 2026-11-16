import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.dependencies import get_current_user, get_processing_service
from app.core.config import Settings
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models import ProcessingJob, TranscriptSegmentModel, User, Video, VideoTargetLanguage
from app.application.video.dubbing.pipeline_service import DubbingPipelineService
from app.application.video.processing_service import ProcessingService


class NoCommonWork:
    async def extract_wav(self, *_args):
        raise AssertionError('Fast retry must not extract or transcribe again')

    async def transcribe(self, *_args, **_kwargs):
        raise AssertionError('Fast retry must keep the saved transcript')


class SuccessfulTarget:
    async def process(self, *, db, target, **_kwargs):
        target.status = 'completed'
        target.progress = 100
        db.commit()


class ProcessingRetryAPITests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)
        self.storage = tempfile.TemporaryDirectory()
        settings = Settings(_env_file=None, STORAGE_ROOT=Path(self.storage.name),
                            AZURE_TRANSLATOR_KEY='test-key', AZURE_TRANSLATOR_REGION='test-region',
                            AZURE_SPEECH_KEY='test-key', AZURE_SPEECH_REGION='test-region')
        pipeline = DubbingPipelineService(settings=settings, ffmpeg=NoCommonWork(),
                                         transcription=NoCommonWork(), subtitles=None, targets=SuccessfulTarget())
        service = ProcessingService(pipeline, settings)
        with self.Session() as db:
            self.owner = User(email='retry-owner@test.invalid', password_hash='unused', display_name='Owner')
            db.add(self.owner)
            db.flush()
            video = Video(user_id=self.owner.id, title='Retry', original_filename='source.mp4',
                          source_path='source.mp4', source_language='vi', detected_language='vi',
                          duration_seconds=1, file_size=1, status='failed', overall_progress=48,
                          error_message='Azure Translator HTTP 502')
            video.target_languages.append(VideoTargetLanguage(target_language='zh-Hans',
                voice_provider='azure-speech', voice_id='zh-CN-XiaoxiaoNeural',
                voice_display_name='Xiaoxiao', speech_rate=0, generate_subtitle=False, status='failed'))
            video.transcript_segments.append(TranscriptSegmentModel(segment_index=1, start_time=0,
                end_time=1, text='Xin chào', corrected_text='Xin chào.'))
            video.processing_jobs.append(ProcessingJob(status='failed', progress=48))
            db.add(video)
            db.commit()
            self.video_id = video.id
            self.segment_id = video.transcript_segments[0].id

        def database():
            with self.Session() as db:
                yield db

        app.dependency_overrides[get_db] = database
        app.dependency_overrides[get_current_user] = lambda: self.owner
        app.dependency_overrides[get_processing_service] = lambda: service
        self.session_patch = patch('app.application.video.processing_service.SessionLocal', self.Session)
        self.session_patch.start()
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        self.session_patch.stop()
        app.dependency_overrides.clear()
        self.engine.dispose()
        self.storage.cleanup()

    def test_fast_retry_keeps_transcript_and_skips_the_common_pipeline(self):
        response = self.client.post(f'/api/v1/videos/{self.video_id}/process?reuse_transcript=true')
        self.assertEqual(response.status_code, 202, response.text)
        with self.Session() as db:
            video = db.get(Video, self.video_id)
            self.assertEqual(video.status, 'completed')
            self.assertIsNone(video.error_message)
            self.assertEqual(video.transcript_segments[0].id, self.segment_id)
            self.assertEqual(video.transcript_segments[0].corrected_text, 'Xin chào.')
            self.assertEqual(len(video.processing_jobs), 2)

    def test_fast_retry_without_a_transcript_is_rejected(self):
        with self.Session() as db:
            video = db.get(Video, self.video_id)
            video.transcript_segments.clear()
            db.commit()
        response = self.client.post(f'/api/v1/videos/{self.video_id}/process?reuse_transcript=true')
        self.assertEqual(response.status_code, 409)

    def test_retry_capability_comes_from_saved_segments_not_the_progress_number(self):
        response = self.client.get(f'/api/v1/videos/{self.video_id}/processing')
        self.assertTrue(response.json().get('can_resume', False))
        with self.Session() as db:
            video = db.get(Video, self.video_id)
            video.transcript_segments.clear()
            db.commit()
        response = self.client.get(f'/api/v1/videos/{self.video_id}/processing')
        self.assertFalse(response.json().get('can_resume', False))

    def test_other_user_cannot_resume_the_owner_video(self):
        with self.Session() as db:
            guest = User(email='retry-guest@test.invalid', password_hash='unused', display_name='Guest')
            db.add(guest)
            db.commit()
        app.dependency_overrides[get_current_user] = lambda: guest
        response = self.client.post(f'/api/v1/videos/{self.video_id}/process?reuse_transcript=true')
        self.assertEqual(response.status_code, 404)

