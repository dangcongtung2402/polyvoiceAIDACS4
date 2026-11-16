import tempfile
import unittest
import wave
from pathlib import Path

from app.core.config import Settings
from app.core.exceptions import ServiceConfigurationError
from app.services.media import FFmpegService


class PCMWavDurationTests(unittest.IsolatedAsyncioTestCase):
    async def test_pcm_duration_uses_frames_without_starting_ffprobe(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'tts.wav'
            with wave.open(str(path), 'wb') as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(24000)
                wav.writeframes(b'\x00\x00' * 30000)
            media = FFmpegService(Settings(_env_file=None, FFPROBE_PATH='missing-ffprobe-for-test'))
            self.assertEqual(await media.duration(path), 1.25)

    async def test_non_pcm_wav_falls_back_to_the_media_probe(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / 'compressed.wav'
            path.write_bytes(b'not a supported PCM WAV')
            media = FFmpegService(Settings(_env_file=None, FFPROBE_PATH='missing-ffprobe-for-test'))
            with self.assertRaises(ServiceConfigurationError):
                await media.duration(path)
