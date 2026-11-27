from datetime import datetime

from pydantic import BaseModel


class VideoTargetResponse(BaseModel):
    language_code: str
    voice_id: str
    voice_display_name: str
    speech_rate: int
    generate_subtitle: bool
    status: str
    progress: int
    current_step: str | None = None
    error_message: str | None = None


class VideoCreatedResponse(BaseModel):
    id: str
    title: str
    status: str
    source_language: str
    duration_seconds: float
    file_size: int
    thumbnail_url: str | None
    source_type: str
    source_platform: str | None
    targets: list[VideoTargetResponse]


class VideoListItemResponse(BaseModel):
    id: str
    title: str
    status: str
    source_language: str
    detected_language: str | None
    duration_seconds: float
    file_size: int
    thumbnail_url: str | None
    source_type: str
    source_platform: str | None
    original_video_url: str
    overall_progress: int
    current_step: str | None
    created_at: datetime
    target_languages: list[str]


class VideoDetailResponse(VideoListItemResponse):
    width: int | None
    height: int | None
    codec: str | None
    fps: float | None
    error_message: str | None
    targets: list[VideoTargetResponse]


class ProcessStartResponse(BaseModel):
    video_id: str
    status: str
    message: str


class VideoDeleteResponse(BaseModel):
    id: str
    deleted: bool
    freed_bytes: int


class ProcessingStepResponse(BaseModel):
    key: str
    title: str
    status: str
    progress: int | None


class LanguageProcessingResponse(BaseModel):
    language_code: str
    status: str
    progress: int
    current_step: str | None
    error_message: str | None


class ProcessingStatusResponse(BaseModel):
    video_id: str
    title: str
    thumbnail_url: str | None
    source_language: str
    detected_language: str | None
    duration_seconds: float
    source_type: str
    source_platform: str | None
    status: str
    overall_progress: int
    current_step: str | None
    error_message: str | None
    updated_at: datetime
    common_steps: list[ProcessingStepResponse]
    languages: list[LanguageProcessingResponse]
    can_resume: bool = False


class AudioTrackResponse(BaseModel):
    language_code: str
    is_original: bool
    voice_id: str | None
    voice_display_name: str | None
    video_url: str


class SubtitleTrackResponse(BaseModel):
    language_code: str
    is_original: bool
    url: str
    srt_url: str = ""


class VideoResultResponse(BaseModel):
    id: str
    title: str
    status: str
    source_language: str
    detected_language: str | None
    duration_seconds: float
    file_size: int
    width: int | None
    height: int | None
    thumbnail_url: str | None
    source_type: str
    source_platform: str | None
    created_at: datetime
    audio_tracks: list[AudioTrackResponse]
    subtitle_tracks: list[SubtitleTrackResponse]
