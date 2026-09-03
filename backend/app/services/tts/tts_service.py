import asyncio
import hashlib
from pathlib import Path

from app.core.config import Settings
from app.core.voice_config import preview_sentence
from app.services.tts.base import TTSProvider
from app.services.tts.voice_service import VoiceService


class TTSService:
    def __init__(
        self,
        provider: TTSProvider,
        voice_service: VoiceService,
        settings: Settings,
    ) -> None:
        self._provider = provider
        self._voice_service = voice_service
        self._settings = settings
        self._preview_locks: dict[str, asyncio.Lock] = {}

    def validate_rate(self, rate: int) -> int:
        if not self._settings.TTS_MIN_RATE <= rate <= self._settings.TTS_MAX_RATE:
            raise ValueError(
                "Speech rate must be between "
                f"{self._settings.TTS_MIN_RATE}% and "
                f"+{self._settings.TTS_MAX_RATE}%"
            )
        return rate

    @staticmethod
    def validate_pitch(pitch: int) -> int:
        if not -10 <= pitch <= 10:
            raise ValueError("Speech pitch must be between -10% and +10%")
        return pitch

    async def synthesize(
        self,
        *,
        text: str,
        voice_id: str,
        output_path: Path,
        rate: int = 0,
        pitch: int = 0,
        audio_format: str = "wav",
    ) -> Path:
        rate = self.validate_rate(rate)
        pitch = self.validate_pitch(pitch)
        voice = await self._voice_service.get_voice(voice_id)
        return await self._provider.synthesize(
            text=text,
            voice_id=voice.id,
            locale=voice.locale,
            output_path=output_path,
            rate=rate,
            pitch=pitch,
            audio_format=audio_format,
        )

    async def create_preview(
        self,
        *,
        language_code: str,
        voice_id: str,
        rate: int = 0,
    ) -> Path:
        self.validate_rate(rate)
        voice = await self._voice_service.resolve_voice(language_code, voice_id)

        cache_key = hashlib.sha256(
            f"{voice_id}:{rate}".encode("utf-8")
        ).hexdigest()[:24]
        output_path = (
            self._settings.STORAGE_ROOT / "previews" / f"{cache_key}.mp3"
        )
        lock = self._preview_locks.setdefault(cache_key, asyncio.Lock())
        async with lock:
            if output_path.is_file() and output_path.stat().st_size > 0:
                return output_path

            return await self.synthesize(
                text=preview_sentence(language_code),
                voice_id=voice_id,
                output_path=output_path,
                rate=rate,
                audio_format="mp3",
            )
