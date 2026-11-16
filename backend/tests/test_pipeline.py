import asyncio
import tempfile
import unittest
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.db.base import Base
from app.models import AudioTrack, ProcessingJob, Video, VideoTargetLanguage
from app.repositories import VideoRepository
from app.application.video.dubbing.pipeline_service import DubbingPipelineService
from app.services.speech import TranscriptSegment, TranscriptionResult
from app.services.subtitle_service import SubtitleFiles


class FakeFFmpeg:
    async def extract_wav(self, _source, output):
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(b"wav")
        return output


class FailingFFmpeg(FakeFFmpeg):
    async def extract_wav(self, _source, _output):
        raise RuntimeError("extract failed")


class FakeTranscription:
    async def transcribe(self, _path, source_language=None, progress_callback=None):
        if progress_callback:
            await progress_callback(1.0)
        return TranscriptionResult(
            detected_language=source_language or "vi",
            segments=[
                TranscriptSegment(0.0, 1.0, "Xin chào", 0.9),
                TranscriptSegment(1.0, 2.0, "PolyVoice", 0.8),
            ],
        )


class FakeSubtitles:
    async def generate(self, *, language_code, output_directory, **_kwargs):
        output_directory.mkdir(parents=True, exist_ok=True)
        srt = output_directory / f"{language_code}.srt"
        vtt = output_directory / f"{language_code}.vtt"
        srt.write_text("subtitle", encoding="utf-8")
        vtt.write_text("WEBVTT", encoding="utf-8")
        return SubtitleFiles(srt_path=srt, vtt_path=vtt)


class PartiallyFailingTargets:
    async def process(self, *, db, target, **_kwargs):
        if target.target_language == "ja":
            raise RuntimeError("Japanese provider failed")
        target.status = "completed"
        target.progress = 100
        target.current_step = "Hoàn thành"
        db.commit()


class PipelineStatusTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)
        self.storage = tempfile.TemporaryDirectory()
        self.settings = Settings(
            _env_file=None,
            STORAGE_ROOT=Path(self.storage.name),
        )

    def tearDown(self):
        self.engine.dispose()
        self.storage.cleanup()

    def create_video(self, db: Session) -> Video:
        source = Path(self.storage.name) / "source.mp4"
        source.write_bytes(b"video")
        video = Video(
            title="Pipeline test",
            original_filename="source.mp4",
            source_path=str(source),
            source_language="auto",
            duration_seconds=2,
            file_size=5,
            status="pending",
        )
        for language in ("en", "ja"):
            video.target_languages.append(
                VideoTargetLanguage(
                    target_language=language,
                    voice_provider="azure-speech",
                    voice_id=f"{language}-Voice",
                    voice_display_name=f"{language} Voice",
                    speech_rate=0,
                    generate_subtitle=True,
                )
            )
        video.audio_tracks.append(
            AudioTrack(
                language_code="auto",
                is_original=True,
                video_path=str(source),
                status="ready",
            )
        )
        video.processing_jobs.append(ProcessingJob(status="pending", progress=0))
        db.add(video)
        db.commit()
        return video

    def test_target_failure_produces_partially_completed_video(self):
        with self.Session() as db:
            video = self.create_video(db)
            pipeline = DubbingPipelineService(
                settings=self.settings,
                ffmpeg=FakeFFmpeg(),
                transcription=FakeTranscription(),
                subtitles=FakeSubtitles(),
                targets=PartiallyFailingTargets(),
            )
            asyncio.run(pipeline.process(db=db, video_id=video.id))
            result = VideoRepository(db).get(video.id)
            self.assertEqual(result.status, "partially_completed")
            statuses = {
                target.target_language: target.status
                for target in result.target_languages
            }
            self.assertEqual(statuses, {"en": "completed", "ja": "failed"})

    def test_common_pipeline_failure_marks_video_failed(self):
        with self.Session() as db:
            video = self.create_video(db)
            pipeline = DubbingPipelineService(
                settings=self.settings,
                ffmpeg=FailingFFmpeg(),
                transcription=FakeTranscription(),
                subtitles=FakeSubtitles(),
                targets=PartiallyFailingTargets(),
            )
            with self.assertRaisesRegex(RuntimeError, "extract failed"):
                asyncio.run(pipeline.process(db=db, video_id=video.id))
            result = VideoRepository(db).get(video.id)
            self.assertEqual(result.status, "failed")
            self.assertIn("extract failed", result.error_message)

    def test_all_targets_failed_reports_provider_error_not_one_hundred_percent(self):
        class UnavailableTargets:
            async def process(self, **_kwargs):
                raise RuntimeError('Azure Translator HTTP 502 Bad Gateway')

        with self.Session() as db:
            video = self.create_video(db)
            pipeline = DubbingPipelineService(settings=self.settings, ffmpeg=FakeFFmpeg(),
                transcription=FakeTranscription(), subtitles=FakeSubtitles(), targets=UnavailableTargets())
            asyncio.run(pipeline.process(db=db, video_id=video.id))
            result = VideoRepository(db).get(video.id)
            self.assertEqual(result.status, 'failed')
            self.assertLess(result.overall_progress, 100)
            self.assertIn('502', result.error_message)

    def test_correction_precedes_subtitle_export_and_target_translation(self):
        exported = []
        target_texts = []
        class Correction:
            async def correct(self, segments):
                return {item.segment_id: item.text + '.' for item in segments}
        class Subtitles(FakeSubtitles):
            async def generate(self, *, segments, **kwargs):
                exported.extend(item.text for item in segments)
                return await super().generate(**kwargs)
        class Targets:
            async def process(self, *, transcript_segments, target, db, **kwargs):
                target_texts.extend(item.corrected_text or item.text for item in transcript_segments)
                target.status = 'completed'; db.commit()
        with self.Session() as db:
            video = self.create_video(db)
            pipeline = DubbingPipelineService(settings=self.settings, ffmpeg=FakeFFmpeg(),
                transcription=FakeTranscription(), subtitles=Subtitles(), targets=Targets(), correction=Correction())
            asyncio.run(pipeline.process(db=db, video_id=video.id))
            self.assertEqual(exported, ['Xin chào.', 'PolyVoice.'])
            self.assertEqual(target_texts[:2], exported)
            result = VideoRepository(db).get(video.id)
            self.assertEqual(result.transcript_segments[0].text, 'Xin chào')
