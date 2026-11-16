import uuid
from typing import Literal

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_current_user,
    get_processing_service,
    get_video_service,
    get_video_source_service,
)
from app.db.session import get_db
from app.repositories import VideoRepository
from app.models import User
from app.schemas.dubbing import parse_targets
from app.schemas.video import (
    ProcessStartResponse,
    ProcessingStatusResponse,
    VideoCreatedResponse,
    VideoDetailResponse,
    VideoDeleteResponse,
    VideoListItemResponse,
    VideoResultResponse,
)
from app.schemas.video_source import (
    VideoUrlAnalyzeRequest,
    VideoUrlAnalyzeResponse,
    VideoUrlCreateRequest,
)
from app.application.video.processing_service import ProcessingService
from app.application.video.video_service import VideoService
from app.services.video_source import (
    AcquisitionTimeoutError,
    InvalidSourceUrlError,
    ProtectedSourceError,
    SourceLimitExceededError,
    SourceUnavailableError,
    UnsupportedSourceError,
    VideoSourceService,
)


router = APIRouter(prefix="/videos", tags=["videos"])

VideoStatusFilter = Literal[
    "uploaded",
    "pending",
    "queued",
    "processing",
    "completed",
    "partially_completed",
    "failed",
]


def parse_video_id(raw_id: str) -> uuid.UUID:
    try:
        return uuid.UUID(raw_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail="Video not found") from error


def require_video(db: Session, raw_id: str, user: User):
    video = VideoRepository(db).get(parse_video_id(raw_id), user_id=user.id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    return video


def source_http_error(error: Exception) -> HTTPException:
    if isinstance(error, AcquisitionTimeoutError):
        return HTTPException(status_code=504, detail=str(error))
    if isinstance(
        error,
        (
            InvalidSourceUrlError,
            UnsupportedSourceError,
            ProtectedSourceError,
            SourceLimitExceededError,
            SourceUnavailableError,
        ),
    ):
        return HTTPException(status_code=422, detail=str(error))
    return HTTPException(
        status_code=502,
        detail="Không thể truy cập video. Hãy kiểm tra liên kết hoặc tải tệp lên.",
    )


@router.post("", response_model=VideoCreatedResponse, status_code=status.HTTP_201_CREATED)
async def create_video(
    file: UploadFile = File(...),
    title: str = Form(..., min_length=1, max_length=255),
    source_language: str = Form(default="auto", min_length=2, max_length=16),
    targets: str = Form(...),
    generate_subtitles: bool = Form(default=True),
    db: Session = Depends(get_db),
    service: VideoService = Depends(get_video_service),
    current_user: User = Depends(get_current_user),
) -> VideoCreatedResponse:
    parsed_targets = [
        item.model_copy(
            update={"generate_subtitle": item.generate_subtitle and generate_subtitles}
        )
        for item in parse_targets(targets)
    ]
    video = await service.create(
        db=db,
        upload=file,
        title=title,
        source_language=source_language,
        targets=parsed_targets,
        user=current_user,
    )
    return service.created_response(video)


@router.post("/url/analyze", response_model=VideoUrlAnalyzeResponse)
async def analyze_video_url(
    request: VideoUrlAnalyzeRequest,
    source_service: VideoSourceService = Depends(get_video_source_service),
    _current_user: User = Depends(get_current_user),
) -> VideoUrlAnalyzeResponse:
    try:
        metadata = await source_service.analyze(request.url)
    except Exception as error:
        raise source_http_error(error) from error
    return VideoUrlAnalyzeResponse(
        source_type="youtube",
        source_platform=metadata.source_platform,
        source_url=metadata.canonical_url,
        title=metadata.title,
        duration_seconds=metadata.duration_seconds,
        thumbnail_url=metadata.thumbnail_url,
        has_video=metadata.has_video,
        has_audio=metadata.has_audio,
        available=True,
    )


@router.post(
    "/url",
    response_model=VideoCreatedResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_video_from_url(
    request: VideoUrlCreateRequest,
    db: Session = Depends(get_db),
    service: VideoService = Depends(get_video_service),
    source_service: VideoSourceService = Depends(get_video_source_service),
    current_user: User = Depends(get_current_user),
) -> VideoCreatedResponse:
    try:
        metadata = await source_service.analyze(request.url)
    except Exception as error:
        raise source_http_error(error) from error
    targets = [
        target.model_copy(
            update={
                "generate_subtitle": (
                    target.generate_subtitle and request.generate_subtitles
                )
            }
        )
        for target in request.targets
    ]
    video = await service.register_url_video(
        db=db,
        metadata=metadata,
        title=request.title,
        source_language=request.source_language,
        targets=targets,
        user=current_user,
    )
    return service.created_response(video)


@router.post(
    "/{video_id}/process",
    response_model=ProcessStartResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def start_processing(
    video_id: str,
    background_tasks: BackgroundTasks,
    reuse_transcript: bool = Query(default=False),
    db: Session = Depends(get_db),
    service: ProcessingService = Depends(get_processing_service),
    current_user: User = Depends(get_current_user),
) -> ProcessStartResponse:
    parsed_id = parse_video_id(video_id)
    require_video(db, video_id, current_user)
    try:
        if reuse_transcript:
            service.queue(db, parsed_id, reuse_transcript=True)
        else:
            service.queue(db, parsed_id)
    except LookupError as error:
        raise HTTPException(status_code=404, detail="Video not found") from error
    except RuntimeError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    if reuse_transcript:
        background_tasks.add_task(service.run, parsed_id, reuse_transcript=True)
    else:
        background_tasks.add_task(service.run, parsed_id)
    return ProcessStartResponse(
        video_id=video_id,
        status="queued",
        message="Video processing has been queued",
    )


@router.get("/{video_id}/processing", response_model=ProcessingStatusResponse)
def processing_status(
    video_id: str,
    db: Session = Depends(get_db),
    service: ProcessingService = Depends(get_processing_service),
    current_user: User = Depends(get_current_user),
) -> ProcessingStatusResponse:
    return service.status_response(require_video(db, video_id, current_user))


@router.get("/{video_id}/result", response_model=VideoResultResponse)
def video_result(
    video_id: str,
    db: Session = Depends(get_db),
    service: VideoService = Depends(get_video_service),
    current_user: User = Depends(get_current_user),
) -> VideoResultResponse:
    return service.result_response(require_video(db, video_id, current_user))


@router.get("", response_model=list[VideoListItemResponse])
def list_videos(
    search: str | None = Query(default=None, max_length=255),
    status_filter: VideoStatusFilter | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    service: VideoService = Depends(get_video_service),
    current_user: User = Depends(get_current_user),
) -> list[VideoListItemResponse]:
    videos = VideoRepository(db).list(
        user_id=current_user.id, search=search, status=status_filter
    )
    return [service.list_response(video) for video in videos]


@router.get("/{video_id}", response_model=VideoDetailResponse)
def video_detail(
    video_id: str,
    db: Session = Depends(get_db),
    service: VideoService = Depends(get_video_service),
    current_user: User = Depends(get_current_user),
) -> VideoDetailResponse:
    return service.detail_response(require_video(db, video_id, current_user))


@router.delete("/{video_id}", response_model=VideoDeleteResponse)
def delete_video(
    video_id: str,
    db: Session = Depends(get_db),
    service: VideoService = Depends(get_video_service),
    current_user: User = Depends(get_current_user),
) -> VideoDeleteResponse:
    video = require_video(db, video_id, current_user)
    try:
        freed_bytes = service.delete(db=db, video=video)
    except RuntimeError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return VideoDeleteResponse(id=video_id, deleted=True, freed_bytes=freed_bytes)
