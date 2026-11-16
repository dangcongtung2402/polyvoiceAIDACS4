import asyncio
import io
import tempfile
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from faster_whisper.audio import decode_audio

from app.services.speech import TranscriptionService
from app.services.speech.transcription_service import get_whisper_model
from app.services.subtitle_service import SubtitleSegment, SubtitleService


class CopyingSubtitleConverter:
    async def convert_srt_to_vtt(self, source_path: Path, output_path: Path):
        output_path.write_text(
            "WEBVTT\n\n" + source_path.read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        return output_path


class WhisperAndSubtitleTests(unittest.TestCase):
    def tearDown(self):
        get_whisper_model.cache_clear()

    def test_installed_whisper_decoder_reads_pcm_wav_without_metadata_api_error(self):
        # Exercise the real dependency boundary; model mocks bypass audio decoding.
        audio = io.BytesIO()
        with wave.open(audio, "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(16000)
            output.writeframes(b"\x00\x20" * 16000)
        audio.seek(0)

        samples = decode_audio(audio, sampling_rate=16000)

        self.assertEqual(samples.shape, (16000,))
        self.assertEqual(str(samples.dtype), "float32")
        self.assertTrue((samples == 0.25).all())

    def test_whisper_model_is_loaded_once_and_reused(self):
        class FakeModel:
            def transcribe(self, _path, **_kwargs):
                segments = [
                    SimpleNamespace(
                        start=0.0,
                        end=1.25,
                        text=" Hello ",
                        avg_logprob=-0.1,
                    )
                ]
                return segments, SimpleNamespace(language="en", duration=1.25)

        with tempfile.TemporaryDirectory() as temporary_directory:
            audio = Path(temporary_directory) / "speech.wav"
            audio.write_bytes(b"test input")
            with patch(
                "app.services.speech.transcription_service.WhisperModel",
                return_value=FakeModel(),
            ) as constructor:
                get_whisper_model.cache_clear()
                service = TranscriptionService()
                first = asyncio.run(service.transcribe(audio))
                second = asyncio.run(service.transcribe(audio, source_language="en"))

        self.assertEqual(constructor.call_count, 1)
        self.assertEqual(first.detected_language, "en")
        self.assertEqual(second.segments[0].text, "Hello")
        self.assertGreater(second.segments[0].confidence, 0.8)

    def test_whisper_reports_real_segment_progress(self):
        class FakeModel:
            def transcribe(self, _path, **_kwargs):
                return (
                    [
                        SimpleNamespace(
                            start=0.0,
                            end=2.0,
                            text="Progress",
                            avg_logprob=-0.1,
                        )
                    ],
                    SimpleNamespace(language="en", duration=4.0),
                )

        progress: list[float] = []
        with tempfile.TemporaryDirectory() as temporary_directory:
            audio = Path(temporary_directory) / "speech.wav"
            audio.write_bytes(b"test input")
            with patch(
                "app.services.speech.transcription_service.WhisperModel",
                return_value=FakeModel(),
            ):
                get_whisper_model.cache_clear()
                asyncio.run(
                    TranscriptionService().transcribe(
                        audio,
                        progress_callback=progress.append,
                    )
                )

        self.assertIn(0.5, progress)
        self.assertEqual(progress[-1], 1.0)

    def test_utf8_subtitle_timestamps_are_preserved(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            output = Path(temporary_directory)
            files = asyncio.run(
                SubtitleService(CopyingSubtitleConverter()).generate(
                    segments=[
                        SubtitleSegment(0.125, 1.5, "Xin chào 日本語"),
                        SubtitleSegment(2.0, 3.075, "PolyVoice AI"),
                    ],
                    language_code="vi",
                    output_directory=output,
                )
            )
            content = files.srt_path.read_text(encoding="utf-8")

        self.assertIn("00:00:00,125 --> 00:00:01,500", content)
        self.assertIn("00:00:02,000 --> 00:00:03,075", content)
        self.assertIn("Xin chào 日本語", content)

    def test_invalid_subtitle_ranges_are_rejected(self):
        service = SubtitleService(CopyingSubtitleConverter())
        with tempfile.TemporaryDirectory() as temporary_directory:
            for segments in (
                [SubtitleSegment(1.0, 1.0, "Invalid")],
                [
                    SubtitleSegment(2.0, 3.0, "Second"),
                    SubtitleSegment(1.0, 1.5, "First"),
                ],
                [SubtitleSegment(0.0, 1.0, "   ")],
            ):
                with self.subTest(segments=segments), self.assertRaises(ValueError):
                    asyncio.run(
                        service.generate(
                            segments=segments,
                            language_code="en",
                            output_directory=Path(temporary_directory),
                        )
                    )
