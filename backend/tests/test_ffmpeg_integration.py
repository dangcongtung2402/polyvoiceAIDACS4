import asyncio
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from app.core.config import Settings
from app.application.video.dubbing import AudioSegment, SynchronizationService
from app.services.media import FFmpegService


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg is required")
class FFmpegIntegrationTests(unittest.TestCase):
    def test_windows_selector_loop_falls_back_to_threaded_subprocess(self):
        async def run_fallback() -> None:
            service = FFmpegService(Settings(_env_file=None))
            completed = subprocess.CompletedProcess(
                args=["ffprobe"],
                returncode=0,
                stdout=b'{"streams": [], "format": {}}',
                stderr=b"",
            )
            with patch(
                "app.services.media.ffmpeg_service.asyncio.create_subprocess_exec",
                new=AsyncMock(side_effect=NotImplementedError),
            ), patch(
                "app.services.media.ffmpeg_service.subprocess.run",
                return_value=completed,
            ) as blocking_run:
                result = await service._run("ffprobe", "-version")

            self.assertEqual(result, completed.stdout)
            blocking_run.assert_called_once()

        asyncio.run(run_fallback())

    def test_extract_synchronize_and_mux_with_local_binaries(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            source_video = root / "source.mp4"
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=c=blue:s=320x240:d=3",
                    "-f",
                    "lavfi",
                    "-i",
                    "sine=frequency=440:duration=3",
                    "-shortest",
                    "-c:v",
                    "libx264",
                    "-c:a",
                    "aac",
                    str(source_video),
                ],
                check=True,
                capture_output=True,
            )

            async def run_pipeline() -> None:
                ffmpeg = FFmpegService(Settings(_env_file=None))
                source_wav = await ffmpeg.extract_wav(source_video, root / "source.wav")
                self.assertAlmostEqual(await ffmpeg.duration(source_wav), 3.0, delta=0.1)
                concatenated = await ffmpeg.concatenate_audio(
                    [source_wav, source_wav],
                    root / "concatenated.wav",
                )
                self.assertAlmostEqual(
                    await ffmpeg.duration(concatenated),
                    6.0,
                    delta=0.15,
                )

                source_srt = root / "captions.srt"
                source_srt.write_text(
                    "1\n00:00:00,000 --> 00:00:01,000\nPolyVoice AI\n",
                    encoding="utf-8",
                )
                output_vtt = await ffmpeg.convert_srt_to_vtt(
                    source_srt,
                    root / "captions.vtt",
                )
                self.assertTrue(
                    output_vtt.read_text(encoding="utf-8").startswith("WEBVTT")
                )

                synchronizer = SynchronizationService(ffmpeg)
                dubbed_audio = await synchronizer.synchronize(
                    [
                        AudioSegment(source_wav, 0.0, 1.0),
                        AudioSegment(source_wav, 1.5, 2.5),
                    ],
                    root / "segments",
                    root / "dubbed.wav",
                )
                output_video = await ffmpeg.mux_video_audio(
                    source_video,
                    dubbed_audio,
                    root / "output.mp4",
                )
                self.assertTrue(output_video.is_file())
                self.assertGreater(output_video.stat().st_size, 0)

                batched_audio = await ffmpeg.compose_timeline(
                    [(source_wav, index * 0.01) for index in range(70)],
                    root / "batched.wav",
                    batch_size=16,
                    work_directory=root / "timeline-batches",
                )
                self.assertTrue(batched_audio.is_file())
                self.assertGreater(await ffmpeg.duration(batched_audio), 2.5)

            asyncio.run(run_pipeline())
