import asyncio
import time
from dataclasses import replace

from app.core.language_config import normalize_language, voice_matches_language
from app.core.voice_config import RECOMMENDED_VOICE_IDS
from app.services.tts.base import TTSProvider, Voice


class VoiceService:
    def __init__(self, provider: TTSProvider, cache_ttl_seconds: int = 3600) -> None:
        self._provider = provider
        self._cache_ttl_seconds = cache_ttl_seconds
        self._voices: list[Voice] = []
        self._cached_at = 0.0
        self._lock = asyncio.Lock()

    async def list_voices(self, language: str | None = None) -> list[Voice]:
        async with self._lock:
            cache_expired = (
                not self._voices
                or time.monotonic() - self._cached_at
                >= self._cache_ttl_seconds
            )
            if cache_expired:
                self._voices = await self._provider.list_voices()
                self._cached_at = time.monotonic()

        if not language:
            recommended_ids = set(RECOMMENDED_VOICE_IDS.values())
            return [
                replace(
                    voice,
                    recommended=voice.id in recommended_ids,
                )
                for voice in self._voices
            ]
        normalized = normalize_language(language)
        matches = [
            voice
            for voice in self._voices
            if voice_matches_language(voice.locale, normalized)
        ]
        if not matches:
            return []
        configured_id = RECOMMENDED_VOICE_IDS.get(normalized)
        recommended_id = (
            configured_id
            if any(voice.id == configured_id for voice in matches)
            else matches[0].id
        )
        return [
            replace(
                voice,
                language_code=normalized,
                recommended=voice.id == recommended_id,
            )
            for voice in matches
        ]

    async def get_voice(self, voice_id: str) -> Voice:
        voices = await self.list_voices()
        voice = next((item for item in voices if item.id == voice_id), None)
        if voice is None:
            raise ValueError("The selected Azure Speech voice is not valid")
        return voice

    async def get_recommended_voice(self, language_code: str) -> Voice:
        voices = await self.list_voices(language_code)
        if not voices:
            raise ValueError(
                f"Azure Speech returned no voice for {language_code}"
            )
        return next((voice for voice in voices if voice.recommended), voices[0])

    async def resolve_voice(
        self,
        language_code: str,
        voice_id: str | None,
    ) -> Voice:
        normalized = normalize_language(language_code)
        voice = (
            await self.get_voice(voice_id)
            if voice_id
            else await self.get_recommended_voice(normalized)
        )
        if not voice_matches_language(voice.locale, normalized):
            raise ValueError(
                f"Voice {voice.id} does not match language {normalized}"
            )
        return voice
