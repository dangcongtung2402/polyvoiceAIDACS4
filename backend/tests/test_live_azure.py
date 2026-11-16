"""Opt-in Azure smoke tests, including a synthetic video-sized translation batch."""
import os
import tempfile
import time
import unittest
from pathlib import Path

from app.core.config import settings
from app.services.translation import AzureTranslatorProvider
from app.services.tts import AzureSpeechProvider, VoiceService, TTSService
from app.services.media import FFmpegService


@unittest.skipUnless(os.environ.get('POLYVOICE_RUN_LIVE') == '1', 'Live Azure test is opt-in')
class LiveAzureTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_video_sized_chinese_translation_batch(self):
        self.assertTrue(settings.azure_translator_configured)
        # Synthetic only: never read or resend a user's saved transcript.
        texts = [('Đây là câu kiểm tra kết nối Azure, không phải nội dung video. ' * 2)[:68]
                 for _ in range(119)]
        texts[-1] += '.' * 21
        provider = AzureTranslatorProvider(settings)
        started = time.perf_counter()
        try:
            result = await provider.translate_batch(texts, 'vi', 'zh-Hans')
            self.assertEqual(len(result), 119)
            self.assertTrue(all(value.strip() for value in result))
            self.assertTrue(all(output != source for output, source in zip(result, texts, strict=True)))
            print(f'Synthetic Azure batch: 119 segments, {sum(map(len, texts))} characters, '
                  f'{time.perf_counter() - started:.3f}s')
        finally:
            if provider._client is not None:
                provider._client.close()

    async def test_real_vi_to_chinese_translation_and_selected_voice(self):
        self.assertTrue(settings.azure_translator_configured)
        self.assertTrue(settings.azure_speech_configured)
        source = 'Xin chào. Đây là kiểm thử PolyVoice.'
        translated = await AzureTranslatorProvider(settings).translate(source, 'vi', 'zh-Hans')
        self.assertTrue(translated.strip())
        self.assertNotEqual(translated, source)
        provider = AzureSpeechProvider(settings)
        voices = VoiceService(provider)
        with tempfile.TemporaryDirectory(prefix='polyvoice-live-chinese-') as directory:
            output = Path(directory) / 'zh-Hans.wav'
            await TTSService(provider, voices, settings).synthesize(
                text=translated, voice_id='zh-CN-XiaoxiaoNeural', output_path=output)
            validation = await FFmpegService(settings).validate_media_file(
                output, require_video=False, require_audio=True)
            self.assertGreater(validation.duration_seconds, .1)
            self.assertTrue(validation.has_audio)

    async def test_real_translation_and_vi_synthesis(self):
        self.assertTrue(settings.azure_translator_configured)
        self.assertTrue(settings.azure_speech_configured)
        translated = await AzureTranslatorProvider(settings).translate_batch(
            ['Hello. Welcome to PolyVoice.'], 'en', 'vi')
        self.assertEqual(len(translated), 1)
        self.assertTrue(translated[0].strip())
        self.assertNotEqual(translated[0], 'Hello. Welcome to PolyVoice.')
        provider = AzureSpeechProvider(settings)
        voices = VoiceService(provider)
        voice = await voices.get_recommended_voice('vi')
        with tempfile.TemporaryDirectory(prefix='polyvoice-live-azure-') as directory:
            output = Path(directory) / 'vi.wav'
            await TTSService(provider, voices, settings).synthesize(
                text=translated[0], voice_id=voice.id, output_path=output)
            self.assertGreater(output.stat().st_size, 100)
            self.assertGreater(await FFmpegService(settings).duration(output), .1)
