from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    APP_NAME: str = "PolyVoice AI"
    APP_ENV: str = "development"

    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = "postgresql+psycopg://polyvoice_user@localhost:5432/polyvoice"

    SECRET_KEY: str = "development-only-change-me"
    ACCESS_TOKEN_EXPIRE_SECONDS: int = Field(default=604800, ge=300, le=2592000)

    CORS_ORIGINS: str = "http://localhost:5173"

    AZURE_TRANSLATOR_KEY: str = ""
    AZURE_TRANSLATOR_REGION: str = ""
    AZURE_TRANSLATOR_ENDPOINT: str = "https://api.cognitive.microsofttranslator.com"

    AZURE_SPEECH_KEY: str = ""
    AZURE_SPEECH_REGION: str = ""

    WHISPER_MODEL: str = "small"
    WHISPER_DEVICE: str = "cpu"
    WHISPER_COMPUTE_TYPE: str = "int8"
    WHISPER_BEAM_SIZE: int = Field(default=1, ge=1, le=5)

    TTS_CONCURRENCY: int = Field(default=4, ge=1, le=8)
    FFMPEG_SEGMENT_CONCURRENCY: int = Field(default=4, ge=1, le=8)
    FFMPEG_TIMELINE_BATCH_SIZE: int = Field(default=32, ge=8, le=64)

    FFMPEG_PATH: str = "ffmpeg"
    FFPROBE_PATH: str = "ffprobe"
    FFMPEG_VIDEO_ENCODER: str = "libx264"

    STORAGE_ROOT: Path = BACKEND_DIR / "storage"
    MAX_VIDEO_SIZE_BYTES: int = 2 * 1024 * 1024 * 1024
    MAX_VIDEO_DURATION_SECONDS: int = 3600
    VOICE_CACHE_TTL_SECONDS: int = 3600
    TTS_MIN_RATE: int = -20
    TTS_MAX_RATE: int = 20
    AZURE_MAX_RETRIES: int = Field(default=2, ge=0, le=5)
    AZURE_RETRY_BASE_SECONDS: float = Field(default=0.5, ge=0.0, le=10.0)

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @field_validator("STORAGE_ROOT", mode="before")
    @classmethod
    def default_empty_storage_root(cls, value):
        return BACKEND_DIR / "storage" if value in (None, "") else value

    @property
    def cors_origins_list(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.CORS_ORIGINS.split(",")
            if origin.strip()
        ]

    @property
    def azure_translator_configured(self) -> bool:
        return bool(self.AZURE_TRANSLATOR_KEY and self.AZURE_TRANSLATOR_REGION)

    @property
    def azure_speech_configured(self) -> bool:
        return bool(self.AZURE_SPEECH_KEY and self.AZURE_SPEECH_REGION)

    def missing_azure_translator_variables(self) -> list[str]:
        return [
            name
            for name, value in (
                ("AZURE_TRANSLATOR_KEY", self.AZURE_TRANSLATOR_KEY),
                ("AZURE_TRANSLATOR_REGION", self.AZURE_TRANSLATOR_REGION),
            )
            if not value
        ]

    def missing_azure_speech_variables(self) -> list[str]:
        return [
            name
            for name, value in (
                ("AZURE_SPEECH_KEY", self.AZURE_SPEECH_KEY),
                ("AZURE_SPEECH_REGION", self.AZURE_SPEECH_REGION),
            )
            if not value
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
