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

        speech_config = self._speech_config()
        speech_config.set_speech_synthesis_output_format(
            speechsdk.SpeechSynthesisOutputFormat.Audio24Khz48KBitRateMonoMp3
            if audio_format == "mp3"
            else speechsdk.SpeechSynthesisOutputFormat.Riff24Khz16BitMonoPcm
        )
        output_path.parent.mkdir(parents=True, exist_ok=True)

        ssml = (
            f'<speak version="1.0" xml:lang="{escape(locale)}">'
            f'<voice name="{escape(voice_id)}">'
            f'<prosody rate="{rate:+d}%" pitch="{pitch:+d}%">'
            f"{escape(text)}"
            "</prosody></voice></speak>"
        )

        def request() -> Path:
            audio_config = speechsdk.audio.AudioOutputConfig(
                filename=str(output_path)
            )
            synthesizer = speechsdk.SpeechSynthesizer(
                speech_config=speech_config,
                audio_config=audio_config,
            )
            result = synthesizer.speak_ssml_async(ssml).get()
            if result.reason != speechsdk.ResultReason.SynthesizingAudioCompleted:
                cancellation = speechsdk.SpeechSynthesisCancellationDetails(
                    result
                )
                raise SpeechProviderError(
                    "Azure Speech synthesis failed: "
                    f"{cancellation.reason}; {cancellation.error_details}"
                )
            return output_path

        try:
            return await run_sync_with_retry(
                request,
                should_retry=_is_transient_speech_error,
                max_retries=self._settings.AZURE_MAX_RETRIES,
                base_delay_seconds=self._settings.AZURE_RETRY_BASE_SECONDS,
                operation_name="azure_speech_synthesis",
            )
        except SpeechProviderError:
            raise
        except Exception as error:
            raise SpeechProviderError(
                f"Azure Speech synthesis failed: {error}"
            ) from error
