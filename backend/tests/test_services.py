import asyncio
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from azure.core.exceptions import ServiceRequestError
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.exceptions import ServiceConfigurationError
from app.core.language_config import (
    SUPPORTED_LANGUAGE_CODES,
    normalize_language,
    whisper_language_code,
)
from app.core.voice_config import preview_sentence
from app.main import app
from app.services.translation import (
    AzureTranslatorProvider,
    TranslationProvider,
    TranslationService,
)
from app.services.tts import (
    AzureSpeechProvider,
    TTSProvider,
    TTSService,
    Voice,
    VoiceService,
)


class FakeTranslationProvider(TranslationProvider):
    def __init__(self) -> None:
        self.call = None

    async def translate(self, text, source_language, target_language):
        self.call = (text, source_language, target_language)
        return f"{target_language}:{text}"


class FakeTTSProvider(TTSProvider):
    def __init__(self) -> None:
        self.synthesis_count = 0
        self.list_count = 0
        self.voices = [
            Voice(
                id="en-US-TestNeural",
                language_code="en",
                locale="en-US",
                display_name="Test",
                gender="Female",
                recommended=True,
            ),
            Voice(
                id="ja-JP-TestNeural",
                language_code="ja",
                locale="ja-JP",
                display_name="Japanese Test",
                gender="Female",
                recommended=False,
            ),
            Voice(
                id="vi-VN-TestNeural",
                language_code="vi",
                locale="vi-VN",
                display_name="Vietnamese Test",
                gender="Male",
                recommended=False,
            ),
            Voice(
                id="zh-CN-TestNeural",
                language_code="zh",
                locale="zh-CN",
                display_name="Simplified Chinese Test",
                gender="Female",
                recommended=False,
            ),
            Voice(
                id="zh-TW-TestNeural",
                language_code="zh",
                locale="zh-TW",
                display_name="Traditional Chinese Test",
                gender="Female",
                recommended=False,
            ),
        ]

    async def list_voices(self, language=None):
        self.list_count += 1
        return self.voices

    async def synthesize(self, **kwargs):
        self.synthesis_count += 1
        await asyncio.sleep(0.01)
        output_path = kwargs["output_path"]
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"preview")
        return output_path


class TranslationServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_all_twenty_languages_and_provider_aliases_are_supported(self):
        self.assertEqual(len(SUPPORTED_LANGUAGE_CODES), 20)
        self.assertEqual(normalize_language("zh"), "zh-Hans")
        self.assertEqual(normalize_language("zh-tw"), "zh-Hant")
        self.assertEqual(normalize_language("tl"), "fil")
        self.assertEqual(whisper_language_code("zh-Hant"), "zh")
        self.assertEqual(whisper_language_code("fil"), "tl")
        self.assertNotEqual(
            preview_sentence("zh-Hans"),
            preview_sentence("zh-Hant"),
        )

    async def test_arbitrary_language_pair_is_forwarded_to_provider(self):
        provider = FakeTranslationProvider()
        service = TranslationService(provider)

        result = await service.translate("Hallo", "de", "ja")

        self.assertEqual(result, "ja:Hallo")
        self.assertEqual(provider.call, ("Hallo", "de", "ja"))

    async def test_required_non_vietnamese_language_pairs(self):
        provider = FakeTranslationProvider()
        service = TranslationService(provider)
        for source, target in (("vi", "en"), ("en", "ja"), ("ja", "vi")):
            with self.subTest(source=source, target=target):
                result = await service.translate("PolyVoice", source, target)
                self.assertEqual(result, f"{target}:PolyVoice")
                self.assertEqual(provider.call, ("PolyVoice", source, target))

    async def test_transient_azure_translation_is_retried_with_a_limit(self):
        class TransientClient:
            def __init__(self):
                self.calls = 0
                self.body = None

            def translate(self, **kwargs):
                self.calls += 1
                self.body = kwargs["body"]
                if self.calls < 3:
                    raise ServiceRequestError("temporary connection failure")
                return [
                    SimpleNamespace(
                        translations=[SimpleNamespace(text="Xin chào")]
                    )
                ]

        test_settings = Settings(
            _env_file=None,
            AZURE_TRANSLATOR_KEY="test-key",
            AZURE_TRANSLATOR_REGION="test-region",
            AZURE_MAX_RETRIES=2,
            AZURE_RETRY_BASE_SECONDS=0,
        )
        provider = AzureTranslatorProvider(test_settings)
        client = TransientClient()
        provider._client = client

        result = await provider.translate("Hello", "en", "vi")

        self.assertEqual(result, "Xin chào")
        self.assertEqual(client.calls, 3)
        self.assertEqual(client.body, ["Hello"])

    async def test_azure_translation_batches_multiple_segments(self):
        class BatchClient:
            def __init__(self):
                self.calls = 0

            def translate(self, **kwargs):
                self.calls += 1
                return [
                    SimpleNamespace(
                        translations=[SimpleNamespace(text=f"de:{text}")]
                    )
                    for text in kwargs["body"]
                ]

        test_settings = Settings(
            _env_file=None,
            AZURE_TRANSLATOR_KEY="test-key",
            AZURE_TRANSLATOR_REGION="test-region",
        )
        provider = AzureTranslatorProvider(test_settings)
        client = BatchClient()
        provider._client = client

        result = await provider.translate_batch(
            [f"segment {index}" for index in range(75)], "en", "de"
        )

        self.assertEqual(len(result), 75)
        self.assertEqual(result[0], "de:segment 0")
        self.assertEqual(result[-1], "de:segment 74")
        self.assertEqual(client.calls, 1)

    async def test_unconfigured_azure_translator_does_not_fake_a_result(self):
        test_settings = Settings(
            _env_file=None,
            AZURE_TRANSLATOR_KEY="",
            AZURE_TRANSLATOR_REGION="",
        )
        service = TranslationService(AzureTranslatorProvider(test_settings))
        with self.assertRaisesRegex(
            ServiceConfigurationError,
            "Azure Translator service is not configured",
        ):
            await service.translate("Hello", "en", "vi")


class TTSServiceTests(unittest.IsolatedAsyncioTestCase):
    async def test_transient_azure_voice_list_is_retried_with_a_limit(self):
        test_settings = Settings(
            _env_file=None,
            AZURE_SPEECH_KEY="test-key",
            AZURE_SPEECH_REGION="test-region",
            AZURE_MAX_RETRIES=2,
            AZURE_RETRY_BASE_SECONDS=0,
        )
        provider = AzureSpeechProvider(test_settings)
        calls = 0

        class PendingVoices:
            def get(self):
                nonlocal calls
                calls += 1
                if calls < 3:
                    raise ConnectionError("temporary connection failure")
                import azure.cognitiveservices.speech as speechsdk

                return SimpleNamespace(
                    reason=speechsdk.ResultReason.VoicesListRetrieved,
                    voices=[
                        SimpleNamespace(
                            locale="en-US",
                            local_name="Test Voice",
                            name="Microsoft Server Speech Text to Speech Voice",
                            short_name="en-US-TestNeural",
                            gender=SimpleNamespace(name="Female"),
                        )
                    ],
                )

        synthesizer = SimpleNamespace(
            get_voices_async=lambda _locale: PendingVoices()
        )
        with patch(
            "app.services.tts.azure_speech_provider.speechsdk.SpeechSynthesizer",
            return_value=synthesizer,
        ):
            voices = await provider.list_voices("en")

        self.assertEqual(calls, 3)
        self.assertEqual(voices[0].id, "en-US-TestNeural")
        self.assertEqual(voices[0].display_name, "Test Voice")

    async def test_azure_synthesizer_is_reused_and_audio_is_saved(self):
        import azure.cognitiveservices.speech as speechsdk

        class PendingAudio:
            def get(self):
                return SimpleNamespace(
                    reason=speechsdk.ResultReason.SynthesizingAudioCompleted,
                    audio_data=b"generated-audio",
                )

        synthesizer = SimpleNamespace(
            speak_ssml_async=lambda _ssml: PendingAudio()
        )
        test_settings = Settings(
            _env_file=None,
            AZURE_SPEECH_KEY="test-key",
            AZURE_SPEECH_REGION="test-region",
        )
        provider = AzureSpeechProvider(test_settings)

        with tempfile.TemporaryDirectory() as temporary_directory, patch(
            "app.services.tts.azure_speech_provider.speechsdk.SpeechSynthesizer",
            return_value=synthesizer,
        ) as synthesizer_factory:
            first_path = Path(temporary_directory) / "first.wav"
            second_path = Path(temporary_directory) / "second.wav"
            await provider.synthesize(
                text="First",
                voice_id="en-US-TestNeural",
                locale="en-US",
                output_path=first_path,
            )
            await provider.synthesize(
                text="Second",
                voice_id="en-US-TestNeural",
                locale="en-US",
                output_path=second_path,
            )

            self.assertEqual(synthesizer_factory.call_count, 1)
            self.assertEqual(first_path.read_bytes(), b"generated-audio")
            self.assertEqual(second_path.read_bytes(), b"generated-audio")

    async def test_recommended_voice_falls_back_to_live_language_voice(self):
        provider = FakeTTSProvider()
        voice = await VoiceService(provider).get_recommended_voice("en")
        self.assertEqual(voice.id, "en-US-TestNeural")
        self.assertTrue(voice.recommended)

    async def test_voice_filtering_uses_one_cached_azure_list(self):
        provider = FakeTTSProvider()
        service = VoiceService(provider)
        english = await service.list_voices("en")
        japanese = await service.list_voices("ja")

        self.assertEqual([voice.language_code for voice in english], ["en"])
        self.assertEqual([voice.locale for voice in japanese], ["ja-JP"])
        self.assertEqual(japanese[0].display_name, "Japanese Test")
        self.assertEqual(japanese[0].gender, "Female")
        self.assertEqual(provider.list_count, 1)

    async def test_chinese_scripts_use_separate_azure_locales(self):
        provider = FakeTTSProvider()
        service = VoiceService(provider)

        simplified = await service.list_voices("zh-Hans")
        traditional = await service.list_voices("zh-Hant")

        self.assertEqual([voice.locale for voice in simplified], ["zh-CN"])
        self.assertEqual([voice.locale for voice in traditional], ["zh-TW"])
        self.assertEqual(simplified[0].language_code, "zh-Hans")
        self.assertEqual(traditional[0].language_code, "zh-Hant")

    async def test_voice_language_mismatch_is_rejected(self):
        provider = FakeTTSProvider()
        with self.assertRaisesRegex(ValueError, "does not match language"):
            await VoiceService(provider).resolve_voice("ja", "en-US-TestNeural")

    async def test_preview_is_cached_by_voice_and_rate(self):
        provider = FakeTTSProvider()
        with tempfile.TemporaryDirectory() as temporary_directory:
            test_settings = Settings(
                _env_file=None,
                STORAGE_ROOT=Path(temporary_directory),
            )
            voices = VoiceService(provider)
            service = TTSService(provider, voices, test_settings)

            first = await service.create_preview(
                language_code="en",
                voice_id="en-US-TestNeural",
                rate=10,
            )
            second = await service.create_preview(
                language_code="en",
                voice_id="en-US-TestNeural",
                rate=10,
            )

            self.assertEqual(first, second)
            self.assertEqual(provider.synthesis_count, 1)

    async def test_concurrent_preview_requests_share_the_same_generation(self):
        provider = FakeTTSProvider()
        with tempfile.TemporaryDirectory() as temporary_directory:
            test_settings = Settings(
                _env_file=None,
                STORAGE_ROOT=Path(temporary_directory),
            )
            service = TTSService(
                provider,
                VoiceService(provider),
                test_settings,
            )
            first, second = await asyncio.gather(
                service.create_preview(
                    language_code="en",
                    voice_id="en-US-TestNeural",
                ),
                service.create_preview(
                    language_code="en",
                    voice_id="en-US-TestNeural",
                ),
            )
            self.assertEqual(first, second)
            self.assertEqual(provider.synthesis_count, 1)

    async def test_rate_outside_v1_limit_is_rejected(self):
        provider = FakeTTSProvider()
        service = TTSService(provider, VoiceService(provider), Settings(_env_file=None))
        with self.assertRaises(ValueError):
            service.validate_rate(21)


class ApiConfigurationTests(unittest.TestCase):
    def test_unconfigured_azure_speech_returns_503(self):
        if not Settings().azure_speech_configured:
            response = TestClient(app).get("/api/v1/voices?language=en")
            self.assertEqual(response.status_code, 503)
            self.assertEqual(
                response.json(),
                {
                    "detail": (
                        "Azure Speech service is not configured. Missing: "
                        "AZURE_SPEECH_KEY, AZURE_SPEECH_REGION"
                    )
                },
            )


if __name__ == "__main__":
    unittest.main()
