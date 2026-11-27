"""Exercise durable recovery with real FFmpeg and authenticated stage callbacks.

Cloud providers and the n8n HTTP transport are deterministic test doubles only.
"""
import asyncio
import io
import json
import shutil
import subprocess
import tempfile
import unittest
import uuid
import wave
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.api.dependencies import get_db, get_n8n_pipeline_service
from app.application.video.dubbing.n8n_pipeline_service import N8nPipelineService, checkpoint, normalize_segments, save
from app.application.video.dubbing.synchronization_service import SynchronizationService
from app.core.config import Settings
from app.core.security import _create_token, create_access_token
from app.db.base import Base
from app.main import app
from app.models import AudioTrack, PipelineCheckpoint, ProcessingJob, User, Video, VideoTargetLanguage
from app.services.media import FFmpegService
from app.services.speech import TranscriptSegment, TranscriptionResult
from app.services.subtitle_service import SubtitleService


class CountingFFmpeg(FFmpegService):
    extractions = 0
    muxes = 0

    async def extract_wav(self, *args):
        self.extractions += 1
        return await super().extract_wav(*args)

    async def mux_video_audio(self, *args):
        self.muxes += 1
        return await super().mux_video_audio(*args)


class SpeechFixture:
    calls = 0

    async def transcribe(self, *args, **kwargs):
        self.calls += 1
        return TranscriptionResult("vi", [TranscriptSegment(0.2, 1.0, "Xin chào"), TranscriptSegment(1.5, 2.4, "PolyVoice")])


class TranslationFixture:
    calls = 0

    async def translate_batch(self, *, texts, **kwargs):
        self.calls += 1
        self.last_texts = texts
        return ["Hello", "PolyVoice"]


class VoiceFixture:
    def __init__(self):
        self.calls = []
        self.fail_second_once = False

    async def synthesize(self, *, text, output_path, **kwargs):
        self.calls.append(text)
        if text == "PolyVoice" and self.fail_second_once:
            self.fail_second_once = False
            raise RuntimeError("Synthetic TTS outage")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(output_path), "wb") as audio:
            audio.setnchannels(1); audio.setsampwidth(2); audio.setframerate(24000)
            audio.writeframes(b"\x00\x20" * 7200)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class N8nRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="polyvoice-n8n-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.config = Settings(_env_file=None, STORAGE_ROOT=self.root, N8N_ENABLED=True,
                               AZURE_TRANSLATOR_KEY="fixture", AZURE_TRANSLATOR_REGION="fixture",
                               AZURE_SPEECH_KEY="fixture", AZURE_SPEECH_REGION="fixture")
        self.engine = create_engine(f"sqlite:///{self.root / 'test.db'}", connect_args={"check_same_thread": False})
        self.addCleanup(self.engine.dispose)
        @event.listens_for(self.engine, "connect")
        def foreign_keys(connection, record):
            connection.execute("PRAGMA foreign_keys=ON")
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)
        self.ffmpeg = CountingFFmpeg(self.config)
        self.speech, self.translation, self.voice = SpeechFixture(), TranslationFixture(), VoiceFixture()
        self.pipeline = N8nPipelineService(ffmpeg=self.ffmpeg, transcription=self.speech, translation=self.translation,
            subtitles=SubtitleService(self.ffmpeg), tts=self.voice, synchronization=SynchronizationService(self.ffmpeg), ai=None)
        source = self.root / "source.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=blue:s=160x120:d=3",
                        "-f", "lavfi", "-i", "sine=frequency=440:duration=3", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(source)], check=True)
        with self.Session() as db:
            user = User(email="n8n@test.local", display_name="Owner", password_hash="fixture")
            db.add(user); db.flush(); self.user_id = user.id
            video = Video(user_id=user.id, title="Recovery", original_filename="source.mp4", source_path=str(source),
                          source_language="vi", duration_seconds=3, status="queued")
            video.target_languages.append(VideoTargetLanguage(target_language="en", voice_provider="azure", voice_id="test", voice_display_name="Fixture", speech_rate=0, generate_subtitle=True))
            video.audio_tracks.append(AudioTrack(language_code="vi", is_original=True, video_path=str(source), status="ready"))
            video.processing_jobs.append(ProcessingJob(status="queued"))
            db.add(video); db.commit(); self.video_id = video.id
        def database():
            with self.Session() as db:
                yield db
        app.dependency_overrides[get_db] = database
        app.dependency_overrides[get_n8n_pipeline_service] = lambda: self.pipeline
        self.client = TestClient(app)
        self.patches = [patch("app.application.video.dubbing.n8n_pipeline_service.settings", self.config),
                        patch("app.api.v1.endpoints.orchestrator.settings", self.config),
                        patch("app.application.video.dubbing.n8n_pipeline_service.urlopen", self.n8n_transport)]
        for item in self.patches: item.start()

    def tearDown(self):
        for item in reversed(self.patches): item.stop()
        self.client.close(); app.dependency_overrides.clear(); self.engine.dispose(); self.temp.cleanup()

    def n8n_transport(self, request, timeout):
        payload = json.loads(request.data)
        payload.update(TRANSID="PV-fixture", TIMESTAMP="2026-11-17T00:00:00Z")
        for stage in ("stt", "translate", "summary", "payload"):
            response = self.client.post(f"/api/v1/orchestrator/stages/{stage}", json=payload,
                                        headers={"Authorization": "Bearer " + payload["pipeline_token"]})
            if response.status_code != 200: raise RuntimeError(response.text)
            payload = response.json()
        return io.BytesIO(json.dumps(payload).encode())

    def run_pipeline(self, reuse_transcript=False):
        with self.Session() as db:
            asyncio.run(self.pipeline.process(db=db, video_id=self.video_id, reuse_transcript=reuse_transcript))

    def test_step_three_failure_resumes_without_extraction_or_stt(self):
        with self.Session() as db:
            video = db.get(Video, self.video_id)
            save(db, checkpoint(db, video), simulate_step3=True)
        with self.assertRaisesRegex(RuntimeError, "Retry"):
            self.run_pipeline()
        self.assertEqual((self.ffmpeg.extractions, self.speech.calls, self.translation.calls), (1, 1, 0))
        with self.Session() as db:
            state = db.get(PipelineCheckpoint, self.video_id)
            self.assertIn("segments", state.data)
            save(db, state, simulate_step3=False)
            db.get(Video, self.video_id).status = "queued"
            db.get(Video, self.video_id).processing_jobs[-1].status = "queued"
            db.commit()
        self.run_pipeline()
        self.assertEqual((self.ffmpeg.extractions, self.speech.calls, self.translation.calls, self.ffmpeg.muxes), (1, 1, 1, 1))
        with self.Session() as db:
            video = db.get(Video, self.video_id)
            self.assertEqual(video.status, "completed")
            path = Path(video.target_languages[0].output_video_path)
            self.assertTrue(path.name.endswith("_dubbed.mp4"))
            self.assertGreater(path.stat().st_size, 1000)
            subtitle = next(t for t in video.subtitle_tracks if not t.is_original)
            self.assertIn("00:00:00,200", Path(subtitle.srt_path).read_text(encoding="utf-8"))
            self.assertTrue(Path(subtitle.vtt_path).read_text(encoding="utf-8").startswith("WEBVTT"))
            self.assertIn("00:00.200", Path(subtitle.vtt_path).read_text(encoding="utf-8"))

    def test_tts_outage_keeps_successful_segments_and_resume_skips_them(self):
        self.voice.fail_second_once = True
        with self.assertRaisesRegex(RuntimeError, "TTS outage"):
            self.run_pipeline()
        with self.Session() as db:
            video = db.get(Video, self.video_id)
            video.status = "queued"; video.processing_jobs[-1].status = "queued"; db.commit()
        self.run_pipeline()
        self.assertEqual(self.voice.calls, ["Hello", "PolyVoice", "PolyVoice"])
        self.assertEqual((self.speech.calls, self.translation.calls, self.ffmpeg.extractions), (1, 1, 1))

    def test_stage_capability_cannot_be_replaced_with_access_token(self):
        with self.Session() as db:
            job = db.get(Video, self.video_id).processing_jobs[-1]
            payload = {"video_id": str(self.video_id), "task_id": str(job.id), "duration_sec": 3,
                       "source_lang": "vi", "target_lang": "en"}
        token = create_access_token(self.user_id, self.config.SECRET_KEY, 300)
        response = self.client.post("/api/v1/orchestrator/stages/stt", json=payload, headers={"Authorization": "Bearer " + token})
        self.assertEqual(response.status_code, 401)
        token = _create_token(uuid.uuid4(), self.config.SECRET_KEY, 300, "pipeline")
        response = self.client.post("/api/v1/orchestrator/stages/stt", json=payload, headers={"Authorization": "Bearer " + token})
        self.assertEqual(response.status_code, 403)

    def test_mkv_source_gets_a_javafx_compatible_original_audio_stream(self):
        mkv = self.root / "source.mkv"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(self.root / "source.mp4"), "-c", "copy", str(mkv)], check=True)
        with self.Session() as db:
            db.get(Video, self.video_id).source_path = str(mkv)
            db.commit()
        self.run_pipeline()
        with self.Session() as db:
            original = next(t for t in db.get(Video, self.video_id).audio_tracks if t.is_original)
            self.assertEqual(Path(original.video_path).suffix, ".mp4")
            metadata = asyncio.run(self.ffmpeg.probe(Path(original.video_path)))
            self.assertEqual(next(s for s in metadata["streams"] if s["codec_type"] == "video")["pix_fmt"], "yuv420p")

    def test_corrected_transcript_invalidates_translation_without_running_stt(self):
        self.run_pipeline()
        with self.Session() as db:
            video = db.get(Video, self.video_id)
            video.transcript_segments[0].corrected_text = "Lời thoại đã hiệu chỉnh"
            video.status = "queued"; video.processing_jobs[-1].status = "queued"; db.commit()
        self.run_pipeline(reuse_transcript=True)
        self.assertEqual(self.speech.calls, 1)
        self.assertEqual(self.translation.calls, 2)
        self.assertEqual(self.translation.last_texts[0], "Lời thoại đã hiệu chỉnh")

    def test_corrupt_video_is_remuxed_without_repeating_stt_translation_or_tts(self):
        self.run_pipeline()
        with self.Session() as db:
            video = db.get(Video, self.video_id)
            Path(video.target_languages[0].output_video_path).write_bytes(b"damaged fixture")
            video.status = "queued"; video.processing_jobs[-1].status = "queued"; db.commit()
        self.run_pipeline(reuse_transcript=True)
        self.assertEqual((self.speech.calls, self.translation.calls, self.ffmpeg.muxes), (1, 1, 2))
        self.assertEqual(self.voice.calls, ["Hello", "PolyVoice"])

    def test_strict_timing_fits_large_tts_overruns(self):
        source, output = self.root / "long.wav", self.root / "fit.wav"
        asyncio.run(self.voice.synthesize(text="Hello", output_path=source))
        asyncio.run(self.ffmpeg.normalize_segment_duration(source, output, 0.05, strict_timing=True))
        self.assertAlmostEqual(asyncio.run(self.ffmpeg.duration(output)), 0.05, places=2)


class SegmentGuardrailTests(unittest.TestCase):
    def test_tails_are_clamped_and_empty_speech_is_rejected(self):
        segments = normalize_segments([{"start_time": 0.25, "end_time": 9, "text": "Real speech"}], 3)
        self.assertEqual(segments[0]["end_time"], 3)
        with self.assertRaises(ValueError): normalize_segments([], 3)
        with self.assertRaises(ValueError): normalize_segments([{"start_time": 0, "end_time": 2, "text": " "}], 3)
