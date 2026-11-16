import asyncio
from pathlib import Path
from xml.sax.saxutils import escape

import azure.cognitiveservices.speech as speechsdk

from app.core.config import Settings
from app.core.exceptions import ServiceConfigurationError, SpeechProviderError
from app.core.language_config import normalize_language, voice_matches_language
from app.services.tts.base import TTSProvider, Voice
from app.utils.retry import run_sync_with_retry


def _is_transient_speech_error(error: Exception) -> bool:
    if isinstance(error, (ConnectionError, TimeoutError)):
        return True
    message = str(error).lower()
    if any(token in message for token in ("401", "403", "authentication", "invalid key")):
        return False
    return any(
        token in message
        for token in (
            "429",
            "too many requests",
            "timeout",
            "connection",
            "temporarily",
            "500",
            "502",
            "503",
            "504",
        )
    )


class AzureSpeechProvider(TTSProvider):
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._synthesizer_pools: dict[
            str, asyncio.LifoQueue[speechsdk.SpeechSynthesizer]
        ] = {}
        self._pool_lock = asyncio.Lock()

    def _speech_config(self) -> speechsdk.SpeechConfig:
        if not self._settings.azure_speech_configured:
            raise ServiceConfigurationError(
                "Azure Speech service is not configured. Missing: "
                + ", ".join(self._settings.missing_azure_speech_variables())
            )
        return speechsdk.SpeechConfig(
            subscription=self._settings.AZURE_SPEECH_KEY,
            region=self._settings.AZURE_SPEECH_REGION,
        )

    def _new_synthesizer(self, audio_format: str) -> speechsdk.SpeechSynthesizer:
        speech_config = self._speech_config()
        speech_config.set_speech_synthesis_output_format(
            speechsdk.SpeechSynthesisOutputFormat.Audio24Khz48KBitRateMonoMp3
            if audio_format == "mp3"
            else speechsdk.SpeechSynthesisOutputFormat.Riff24Khz16BitMonoPcm
        )
        return speechsdk.SpeechSynthesizer(
            speech_config=speech_config,
            audio_config=None,
        )

    async def _acquire_synthesizer(
        self, audio_format: str
    ) -> tuple[
        asyncio.LifoQueue[speechsdk.SpeechSynthesizer],
        speechsdk.SpeechSynthesizer,
    ]:
        async with self._pool_lock:
            pool = self._synthesizer_pools.get(audio_format)
            if pool is None:
                pool = asyncio.LifoQueue(maxsize=self._settings.TTS_CONCURRENCY)
                self._synthesizer_pools[audio_format] = pool
        try:
            return pool, pool.get_nowait()
        except asyncio.QueueEmpty:
            return pool, await asyncio.to_thread(
                self._new_synthesizer, audio_format
            )

    @staticmethod
    def _release_synthesizer(
        pool: asyncio.LifoQueue[speechsdk.SpeechSynthesizer],
        synthesizer: speechsdk.SpeechSynthesizer,
    ) -> None:
        try:
            pool.put_nowait(synthesizer)
        except asyncio.QueueFull:
            # A short-lived burst can create more clients than the steady pool
            # size. Let the extra client be reclaimed instead of blocking.
            pass

    @staticmethod
    def _normalize_voice(voice_info: speechsdk.VoiceInfo) -> Voice:
        locale = voice_info.locale
        display_name = (
            getattr(voice_info, "local_name", "")
            or getattr(voice_info, "name", "")
            or voice_info.short_name
        )
        gender = getattr(voice_info.gender, "name", str(voice_info.gender))
        short_name = voice_info.short_name
        return Voice(
            id=short_name,
            language_code=locale.split("-")[0].lower(),
            locale=locale,
            display_name=display_name,
            gender=gender,
            recommended=False,
        )

    async def list_voices(self, language: str | None = None) -> list[Voice]:
        speech_config = self._speech_config()

        def request() -> list[Voice]:
            synthesizer = speechsdk.SpeechSynthesizer(
                speech_config=speech_config,
                audio_config=None,
            )
            result = synthesizer.get_voices_async("").get()
            if result.reason != speechsdk.ResultReason.VoicesListRetrieved:
                details = getattr(result, "error_details", "Unknown error")
                raise SpeechProviderError(
                    f"Azure Speech voice list request failed: {details}"
                )
            return [self._normalize_voice(item) for item in result.voices]

        try:
            voices = await run_sync_with_retry(
                request,
                should_retry=_is_transient_speech_error,
                max_retries=self._settings.AZURE_MAX_RETRIES,
                base_delay_seconds=self._settings.AZURE_RETRY_BASE_SECONDS,
                operation_name="azure_voice_list",
            )
        except SpeechProviderError:
            raise
        except Exception as error:
            raise SpeechProviderError(
                f"Azure Speech voice list request failed: {error}"
            ) from error
        if language:
            normalized = normalize_language(language)
            voices = [
                voice
                for voice in voices
                if voice_matches_language(voice.locale, normalized)
            ]
        return voices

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
        if not text.strip():
            raise ValueError("Text is required for speech synthesis")
        if audio_format not in {"wav", "mp3"}:
            raise ValueError("Audio format must be wav or mp3")

        output_path.parent.mkdir(parents=True, exist_ok=True)

        ssml = (
            f'<speak version="1.0" xml:lang="{escape(locale)}">'
            f'<voice name="{escape(voice_id)}">'
            f'<prosody rate="{rate:+d}%" pitch="{pitch:+d}%">'
            f"{escape(text)}"
            "</prosody></voice></speak>"
        )

        pool, synthesizer = await self._acquire_synthesizer(audio_format)

        def request() -> Path:
            result = synthesizer.speak_ssml_async(ssml).get()
            if result.reason != speechsdk.ResultReason.SynthesizingAudioCompleted:
                cancellation = speechsdk.SpeechSynthesisCancellationDetails(
                    result
                )
                raise SpeechProviderError(
                    "Azure Speech synthesis failed: "
                    f"{cancellation.reason}; {cancellation.error_details}"
                )
            audio_data = bytes(result.audio_data)
            if not audio_data:
                raise SpeechProviderError(
                    "Azure Speech synthesis returned empty audio"
                )
            output_path.write_bytes(audio_data)
            return output_path

        reusable = False
        try:
            generated = await run_sync_with_retry(
                request,
                should_retry=_is_transient_speech_error,
                max_retries=self._settings.AZURE_MAX_RETRIES,
                base_delay_seconds=self._settings.AZURE_RETRY_BASE_SECONDS,
                operation_name="azure_speech_synthesis",
            )
            reusable = True
            return generated
        except SpeechProviderError:
            raise
        except Exception as error:
            raise SpeechProviderError(
                f"Azure Speech synthesis failed: {error}"
            ) from error
        finally:
            if reusable:
                self._release_synthesizer(pool, synthesizer)
