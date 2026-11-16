import asyncio
import math
import shutil
import struct
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings
from app.db.base import Base
from app.models import (
    AudioTrack,
    ProcessingJob,
    SubtitleTrack,
    TranscriptSegmentModel,
    TranslatedSegment,
    Video,
    VideoTargetLanguage,
)
from app.repositories import VideoRepository
from app.application.video.dubbing.pipeline_service import DubbingPipelineService
from app.application.video.dubbing.synchronization_service import SynchronizationService
from app.application.video.dubbing.target_processing_service import TargetProcessingService
from app.services.media import FFmpegService
from app.services.speech import TranscriptSegment, TranscriptionResult
from app.services.subtitle_service import SubtitleService
from app.services.translation import TranslationProvider, TranslationService
from app.services.tts import TTSProvider, TTSService, Voice, VoiceService


class DeterministicTranscription:
    async def transcribe(
        self,
        _path: Path,
        source_language: str | None = None,
        progress_callback=None,
    ):
        if progress_callback:
            await progress_callback(1.0)
        return TranscriptionResult(
            detected_language=source_language or "vi",
            segments=[
                TranscriptSegment(0.5, 1.5, "Xin chào", 0.96),
                TranscriptSegment(2.0, 3.1, "Đây là PolyVoice", 0.92),
            ],
        )


class DeterministicTranslation(TranslationProvider):
    async def translate(self, text, source_language, target_language):
        translations = {
            "Xin chào": "Hello",
            "Đây là PolyVoice": "This is PolyVoice",
        }
        return translations[text]


class WaveTTSProvider(TTSProvider):
    def __init__(self, duration: float = 0.35):
        self.duration = duration
        self.synthesis_count = 0

    async def list_voices(self, language: str | None = None) -> list[Voice]:
        voices = [
            Voice(
                id="en-US-TestNeural",
                language_code="en",
                locale="en-US",
                display_name="Test Voice",
                gender="Female",
            )
        ]
        return voices if language in (None, "en") else []

    async def synthesize(
        self,
        *,
        text: str,
        voice_id: str,
        locale: str,
        output_path: Path,
        rate: int = 0,
        pitch: int = 0,
        audio_format: str = "wav",
    ) -> Path:
        del text, voice_id, locale, rate, pitch, audio_format
        self.synthesis_count += 1
        output_path.parent.mkdir(parents=True, exist_ok=True)
        sample_rate = 24_000
        frame_count = round(sample_rate * self.duration)
        frames = bytearray()
        for index in range(frame_count):
            sample = round(2_500 * math.sin(2 * math.pi * 440 * index / sample_rate))
            frames.extend(struct.pack("<h", sample))
        with wave.open(str(output_path), "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(sample_rate)
            output.writeframes(frames)
        return output_path


@unittest.skipUnless(
    shutil.which("ffmpeg") and shutil.which("ffprobe"),
    "Local FFmpeg and ffprobe are required",
)
class RealMediaPipelineTests(unittest.TestCase):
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
            FFMPEG_PATH="ffmpeg",
            FFPROBE_PATH="ffprobe",
        )
        self.ffmpeg = FFmpegService(self.settings)

    def tearDown(self):
        self.engine.dispose()
        self.storage.cleanup()

    def _create_source_video(self) -> Path:
        source = Path(self.storage.name) / "videos" / "source.mp4"
        source.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "lavfi",
                "-i",
                "color=c=0x14213d:s=320x180:r=25:d=4",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=330:sample_rate=48000:duration=4",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-shortest",
                str(source),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return source

    def _create_video_record(self, db: Session, source: Path) -> Video:
        video = Video(
            title="Real FFmpeg pipeline",
            original_filename=source.name,
            source_path=str(source),
            source_language="auto",
            duration_seconds=4.0,
            file_size=source.stat().st_size,
            width=320,
            height=180,
            codec="h264",
            fps=25,
            status="queued",
            overall_progress=5,
        )
        video.target_languages.append(
            VideoTargetLanguage(
                target_language="en",
                voice_provider="azure-speech",
                voice_id="en-US-TestNeural",
                voice_display_name="Test Voice",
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
        video.processing_jobs.append(
            ProcessingJob(status="queued", progress=5, current_step="Queued")
        )
        db.add(video)
        db.commit()
        return video

    def test_segment_pipeline_creates_playable_timeline_aligned_output(self):
        source = self._create_source_video()
        provider = WaveTTSProvider()
        voices = VoiceService(provider)
        subtitles = SubtitleService(self.ffmpeg)
        target_service = TargetProcessingService(
            settings=self.settings,
            translation=TranslationService(DeterministicTranslation()),
            tts=TTSService(provider, voices, self.settings),
            subtitles=subtitles,
            synchronization=SynchronizationService(self.ffmpeg),
            ffmpeg=self.ffmpeg,
        )
        pipeline = DubbingPipelineService(
            settings=self.settings,
            ffmpeg=self.ffmpeg,
            transcription=DeterministicTranscription(),
            subtitles=subtitles,
            targets=target_service,
        )

        with self.Session() as db:
            video = self._create_video_record(db, source)
            asyncio.run(pipeline.process(db=db, video_id=video.id))

            db.expire_all()
            result = VideoRepository(db).get(video.id)
            self.assertEqual(result.status, "completed")
            self.assertEqual(result.detected_language, "vi")
            self.assertEqual(result.overall_progress, 100)
            self.assertEqual(len(result.transcript_segments), 2)
            self.assertEqual(
                len(db.scalars(select(TranslatedSegment)).all()),
                2,
            )
            self.assertEqual(len(db.scalars(select(SubtitleTrack)).all()), 2)
            self.assertEqual(len(db.scalars(select(AudioTrack)).all()), 2)

            source_vtt = next(
                track for track in result.subtitle_tracks if track.is_original
            )
            vtt_text = Path(source_vtt.vtt_path).read_text(encoding="utf-8-sig")
            self.assertIn("WEBVTT", vtt_text)
            self.assertIn("Xin chào", vtt_text)

            target = result.target_languages[0]
            output_video = Path(target.output_video_path)
            dubbed_audio = Path(target.dubbed_audio_path)
            output_validation = asyncio.run(
                self.ffmpeg.validate_media_file(
                    output_video,
                    require_video=True,
                    require_audio=True,
                )
            )
            self.assertEqual(output_validation.video_codec, "h264")
            self.assertEqual(output_validation.audio_codec, "aac")
            self.assertAlmostEqual(output_validation.duration_seconds, 4.0, delta=0.5)
            self.assertAlmostEqual(
                asyncio.run(self.ffmpeg.duration(dubbed_audio)),
                3.1,
                delta=0.08,
            )
            self.assertFalse(
                (self.settings.STORAGE_ROOT / "work" / str(video.id)).exists()
            )

    def test_failed_regeneration_preserves_previous_tracks_and_files(self):
        self.test_segment_pipeline_creates_playable_timeline_aligned_output()
        class UnavailableTTS(WaveTTSProvider):
            async def synthesize(self, **kwargs):
                raise RuntimeError('temporary TTS outage')
        provider = UnavailableTTS()
        subtitles = SubtitleService(self.ffmpeg)
        targets = TargetProcessingService(settings=self.settings,
            translation=TranslationService(DeterministicTranslation()),
            tts=TTSService(provider, VoiceService(provider), self.settings),
            subtitles=subtitles, synchronization=SynchronizationService(self.ffmpeg), ffmpeg=self.ffmpeg)
        pipeline = DubbingPipelineService(settings=self.settings, ffmpeg=self.ffmpeg,
            transcription=DeterministicTranscription(), subtitles=subtitles, targets=targets)
        with self.Session() as db:
            video = db.scalar(select(Video))
            old_audio = db.scalar(select(AudioTrack).where(AudioTrack.is_original.is_(False)))
            old_subtitle = db.scalar(select(SubtitleTrack).where(SubtitleTrack.is_original.is_(False)))
            old_ids = (old_audio.id, old_subtitle.id)
            old_files = {path: Path(path).read_bytes() for path in
                (old_audio.audio_path, old_audio.video_path, old_subtitle.vtt_path, old_subtitle.srt_path)}
            old_translations = {item.id for item in db.scalars(select(TranslatedSegment))}
            asyncio.run(pipeline.process(db=db, video_id=video.id, reuse_transcript=True))
            db.expire_all()
            self.assertEqual(db.scalar(select(AudioTrack).where(AudioTrack.is_original.is_(False))).id, old_ids[0])
            self.assertEqual(db.scalar(select(SubtitleTrack).where(SubtitleTrack.is_original.is_(False))).id, old_ids[1])
            self.assertEqual({item.id for item in db.scalars(select(TranslatedSegment))}, old_translations)
            for path, content in old_files.items():
                self.assertEqual(Path(path).read_bytes(), content)

    def test_small_audio_overrun_is_fitted_locally_without_a_second_cloud_synthesis(self):
        source = self._create_source_video()
        provider = WaveTTSProvider(duration=1.1)
        subtitles = SubtitleService(self.ffmpeg)
        targets = TargetProcessingService(settings=self.settings,
            translation=TranslationService(DeterministicTranslation()),
            tts=TTSService(provider, VoiceService(provider), self.settings),
            subtitles=subtitles, synchronization=SynchronizationService(self.ffmpeg), ffmpeg=self.ffmpeg)
        pipeline = DubbingPipelineService(settings=self.settings, ffmpeg=self.ffmpeg,
            transcription=DeterministicTranscription(), subtitles=subtitles, targets=targets)
        with self.Session() as db:
            video = self._create_video_record(db, source)
            asyncio.run(pipeline.process(db=db, video_id=video.id))
            db.refresh(video)
            self.assertEqual(video.status, 'completed')
            self.assertEqual(provider.synthesis_count, 2)
            self.assertAlmostEqual(asyncio.run(self.ffmpeg.duration(
                Path(video.target_languages[0].dubbed_audio_path))), 3.1, delta=0.08)
