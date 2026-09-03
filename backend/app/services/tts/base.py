from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Voice:
    id: str
    language_code: str
    locale: str
    display_name: str
    gender: str
    provider: str = "azure-speech"
    recommended: bool = False


class TTSProvider(ABC):
    @abstractmethod
    async def list_voices(self, language: str | None = None) -> list[Voice]:
        """Return live voices from the provider."""

    @abstractmethod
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
        """Synthesize provider-safe SSML into an audio file."""
