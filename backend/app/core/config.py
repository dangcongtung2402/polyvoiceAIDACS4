from functools import lru_cache
from pathlib import Path
import os

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    APP_NAME: str = "PolyVoice AI"
    APP_ENV: str = "development"

    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = f"sqlite:///{BACKEND_DIR / 'polyvoice.db'}"
    DEMO_ACCOUNTS_ENABLED: bool = False
    N8N_ENABLED: bool = False
    N8N_BASE_URL: str = "http://127.0.0.1:5678"
    N8N_TIMEOUT_SECONDS: float = Field(default=3600, ge=30, le=14400)
    WATCH_ROOM_PORT: int = Field(default=8765, ge=1, le=65535)
    LAN_DISCOVERY_PORT: int = Field(default=41234, ge=1, le=65535)
    WATCH_ROOM_SHARED_CONTROLS: bool = True

    SECRET_KEY: str = "development-only-change-me"
    ACCESS_TOKEN_EXPIRE_SECONDS: int = Field(default=604800, ge=300, le=2592000)

    CORS_ORIGINS: str = ""

    AZURE_TRANSLATOR_KEY: str = ""
    AZURE_TRANSLATOR_REGION: str = ""
    AZURE_TRANSLATOR_ENDPOINT: str = "https://api.cognitive.microsofttranslator.com"

    AZURE_SPEECH_KEY: str = ""
    AZURE_SPEECH_REGION: str = ""

    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = "https://api.openai.com/v1"
    LLM_MODEL: str = ""
    LLM_TIMEOUT_SECONDS: float = Field(default=60.0, ge=5.0, le=300.0)
    SUBTITLE_CORRECTION_ENABLED: bool = False
    LLM_CONTEXT_CHARS: int = Field(default=16000, ge=2000, le=100000)

    NETWORK_HOST: str = "0.0.0.0"
    NETWORK_ADVERTISED_HOST: str = "127.0.0.1"
    NETWORK_STATUS_HOST: str = "127.0.0.1"
    NETWORK_TLS_ENABLED: bool = False
    NETWORK_TLS_CERT_FILE: str = ""
    NETWORK_TLS_KEY_FILE: str = ""
    NETWORK_TLS_CA_FILE: str = ""
    NETWORK_TLS_SERVER_NAME: str = ""
    NETWORK_TCP_PORT: int = Field(default=5000, ge=1, le=65535)
    NETWORK_DISCOVERY_PORT: int = Field(default=5001, ge=1, le=65535)
    NETWORK_SYNC_PORT: int = Field(default=5002, ge=1, le=65535)
    PUBLIC_HTTPS_PORT: int = Field(default=8443, ge=1, le=65535)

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
    MEDIA_URL_TTL_SECONDS: int = Field(default=14400, ge=300, le=86400)
    MAX_VIDEO_SIZE_BYTES: int = 2 * 1024 * 1024 * 1024
    MAX_VIDEO_DURATION_SECONDS: int = 3600
    VIDEO_URL_ANALYZE_TIMEOUT_SECONDS: float = Field(default=30.0, ge=1.0, le=120.0)
    VIDEO_URL_ACQUIRE_TIMEOUT_SECONDS: float = Field(default=900.0, ge=30.0, le=3600.0)
    VIDEO_URL_SOCKET_TIMEOUT_SECONDS: float = Field(default=15.0, ge=1.0, le=60.0)
    VIDEO_URL_MAX_RETRIES: int = Field(default=2, ge=0, le=5)
    YTDLP_JS_RUNTIME: str = "node"
    VOICE_CACHE_TTL_SECONDS: int = 3600
    TTS_MIN_RATE: int = -20
    TTS_MAX_RATE: int = 20
    AZURE_MAX_RETRIES: int = Field(default=2, ge=0, le=5)
    AZURE_RETRY_BASE_SECONDS: float = Field(default=0.5, ge=0.0, le=10.0)
    AZURE_TRANSLATOR_CONNECTION_TIMEOUT_SECONDS: float = Field(default=5.0, ge=0.1, le=30.0)
    AZURE_TRANSLATOR_READ_TIMEOUT_SECONDS: float = Field(default=20.0, ge=0.1, le=120.0)

    model_config = SettingsConfigDict(
        env_file=os.environ.get("POLYVOICE_ENV_FILE", BACKEND_DIR / ".env"),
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

    @property
    def llm_configured(self) -> bool:
        return bool(self.LLM_API_KEY and self.LLM_MODEL and self.LLM_BASE_URL)

    def missing_llm_variables(self) -> list[str]:
        return [
            name
            for name, value in (
                ("LLM_API_KEY", self.LLM_API_KEY),
                ("LLM_BASE_URL", self.LLM_BASE_URL),
                ("LLM_MODEL", self.LLM_MODEL),
            )
            if not value
        ]

    @model_validator(mode="after")
    def validate_production_security(self):
        if self.APP_ENV.lower() == "production":
            if self.DEMO_ACCOUNTS_ENABLED:
                raise ValueError("Demo accounts cannot be enabled in production")
            if (
                self.SECRET_KEY in {"development-only-change-me", "local-studio-development-change-before-sharing"}
                or self.SECRET_KEY.startswith(("replace-", "change-me"))
                or len(self.SECRET_KEY) < 32
            ):
                raise ValueError("Production SECRET_KEY must be unique and at least 32 characters")
            if "*" in self.cors_origins_list:
                raise ValueError("Production CORS_ORIGINS cannot contain a wildcard")
        return self

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def default_database(cls, value):
        return value or f"sqlite:///{BACKEND_DIR / 'polyvoice.db'}"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
