from functools import lru_cache

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import User
from app.repositories import UserRepository
from app.application.video.dubbing import (
    DubbingPipelineService,
    SynchronizationService,
    TargetProcessingService,
)
from app.services.media import FFmpegService, FileService
from app.application.video.processing_service import ProcessingService
from app.services.speech import TranscriptionService
from app.services.subtitle_service import SubtitleService
from app.services.translation import AzureTranslatorProvider, TranslationService
from app.services.tts import AzureSpeechProvider, TTSService, VoiceService
from app.application.video.video_service import VideoService
from app.services.video_source import (
    UploadSourceProvider,
    VideoSourceService,
    YouTubeSourceProvider,
)
from app.services.auth_service import AuthService
from app.ai import AIService, OpenAICompatibleProvider


bearer_scheme = HTTPBearer(auto_error=False)


@lru_cache
def get_auth_service() -> AuthService:
    return AuthService(settings)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Vui lòng đăng nhập để tiếp tục",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized
    try:
        user_id = decode_access_token(credentials.credentials, settings.SECRET_KEY)
    except ValueError:
        raise unauthorized from None
    user = UserRepository(db).get(user_id)
    if user is None or not user.is_active:
        raise unauthorized
    return user


@lru_cache
def get_translation_service() -> TranslationService:
    return TranslationService(AzureTranslatorProvider(settings))


@lru_cache
def get_azure_speech_provider() -> AzureSpeechProvider:
    return AzureSpeechProvider(settings)


@lru_cache
def get_voice_service() -> VoiceService:
    return VoiceService(
        get_azure_speech_provider(),
        cache_ttl_seconds=settings.VOICE_CACHE_TTL_SECONDS,
    )


@lru_cache
def get_tts_service() -> TTSService:
    return TTSService(
        provider=get_azure_speech_provider(),
        voice_service=get_voice_service(),
        settings=settings,
    )


@lru_cache
def get_ffmpeg_service() -> FFmpegService:
    return FFmpegService(settings)


@lru_cache
def get_file_service() -> FileService:
    return FileService(settings)


@lru_cache
def get_transcription_service() -> TranscriptionService:
    return TranscriptionService()


@lru_cache
def get_synchronization_service() -> SynchronizationService:
    return SynchronizationService(get_ffmpeg_service())


@lru_cache
def get_subtitle_service() -> SubtitleService:
    return SubtitleService(get_ffmpeg_service())


@lru_cache
def get_target_processing_service() -> TargetProcessingService:
    return TargetProcessingService(
        settings=settings,
        translation=get_translation_service(),
        tts=get_tts_service(),
        subtitles=get_subtitle_service(),
        synchronization=get_synchronization_service(),
        ffmpeg=get_ffmpeg_service(),
    )


@lru_cache
def get_dubbing_pipeline_service() -> DubbingPipelineService:
    if settings.N8N_ENABLED:
        return get_n8n_pipeline_service()
    return DubbingPipelineService(
        settings=settings,
        ffmpeg=get_ffmpeg_service(),
        transcription=get_transcription_service(),
        subtitles=get_subtitle_service(),
        targets=get_target_processing_service(),
        correction=get_ai_service() if settings.SUBTITLE_CORRECTION_ENABLED else None,
    )


@lru_cache
def get_n8n_pipeline_service():
    from app.application.video.dubbing.n8n_pipeline_service import N8nPipelineService
    return N8nPipelineService(ffmpeg=get_ffmpeg_service(), transcription=get_transcription_service(),
        translation=get_translation_service(), subtitles=get_subtitle_service(), tts=get_tts_service(),
        synchronization=get_synchronization_service(), ai=get_ai_service())


@lru_cache
def get_processing_service() -> ProcessingService:
    return ProcessingService(
        get_dubbing_pipeline_service(),
        settings,
        source_service=get_video_source_service(),
        video_service=get_video_service(),
    )


@lru_cache
def get_video_service() -> VideoService:
    return VideoService(
        settings=settings,
        files=get_file_service(),
        ffmpeg=get_ffmpeg_service(),
        voices=get_voice_service(),
    )


@lru_cache
def get_video_source_service() -> VideoSourceService:
    return VideoSourceService(
        YouTubeSourceProvider(settings),
        UploadSourceProvider(get_file_service()),
    )


@lru_cache
def get_ai_service() -> AIService:
    return AIService(OpenAICompatibleProvider(settings), max_context_chars=settings.LLM_CONTEXT_CHARS)
