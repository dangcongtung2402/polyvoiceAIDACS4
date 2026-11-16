import uuid
import logging
from pathlib import Path
from typing import Callable

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import ServiceConfigurationError
from app.db.session import SessionLocal
from app.models import ProcessingJob
from app.repositories import ProcessingRepository, VideoRepository
from app.schemas.video import (
    LanguageProcessingResponse,
    ProcessingStatusResponse,
    ProcessingStepResponse,
)
from app.application.video.dubbing import DubbingPipelineService
from app.services.video_source import SourceProgress, VideoSourceError, VideoSourceService
from app.application.video.video_service import VideoService
from app.utils.file_utils import media_url


class ProcessingService:
    def __init__(
        self,
        pipeline: DubbingPipelineService,
        settings: Settings,
        *,
        source_service: VideoSourceService | None = None,
        video_service: VideoService | None = None,
        session_factory: Callable[[], Session] | None = None,
    ) -> None:
        self._pipeline = pipeline
        self._settings = settings
        self._source_service = source_service
        self._video_service = video_service
        self._session_factory = session_factory

    def _open_session(self) -> Session:
        factory = self._session_factory or SessionLocal
        return factory()

    def _validate_provider_configuration(self) -> None:
        missing = [
            *self._settings.missing_azure_translator_variables(),
            *self._settings.missing_azure_speech_variables(),
        ]
        if missing:
            raise ServiceConfigurationError(
                "Azure services are not configured. Missing: "
                + ", ".join(missing)
            )
        if self._settings.SUBTITLE_CORRECTION_ENABLED and not self._settings.llm_configured:
            raise ServiceConfigurationError("Subtitle correction requires LLM_API_KEY, LLM_MODEL and LLM_BASE_URL")

    def queue(self, db: Session, video_id: uuid.UUID, *, reuse_transcript: bool = False) -> None:
        video = VideoRepository(db).get_for_update(video_id)
        if video is None:
            raise LookupError("Video not found")
        if video.status in {"queued", "processing"}:
            raise RuntimeError("Video is already being processed")
        if video.status == "completed" and not reuse_transcript:
            raise RuntimeError("Video processing has already completed")
        if reuse_transcript and not video.transcript_segments:
            raise RuntimeError("A transcript is required for regeneration")
        self._validate_provider_configuration()

        repository = ProcessingRepository(db)
        job = repository.get_job(video.id)
        if job is None or job.status != "pending":
            job = ProcessingJob(
                video_id=video.id,
                status="pending",
                progress=0,
                current_step="Đang chờ xử lý",
            )
            db.add(job)
            video.processing_jobs.append(job)

        initial_progress = 1 if video.source_type != "upload" and not video.source_path else 5
        repository.update_video(
            video,
            status="queued",
            progress=initial_progress,
            current_step="Đang chờ xử lý",
            error_message=None,
            job=job,
        )
        for target in video.target_languages:
            ProcessingRepository.update_target(
                target,
                status="pending",
                progress=0,
                current_step="Đang chờ xử lý",
                error_message=None,
            )
        db.commit()

    def _update_acquisition_progress(
        self, video_id: uuid.UUID, source_progress: SourceProgress
    ) -> None:
        with self._open_session() as progress_db:
            video = VideoRepository(progress_db).get(video_id)
            if video is None:
                return
            percent = source_progress.percent
            overall = 5 if percent is None else min(9, 3 + round(percent * 0.06))
            message = "Đang tải video nguồn"
            if percent is not None:
                message += f" ({percent}%)"
            ProcessingRepository(progress_db).update_video(
                video,
                status="processing",
                progress=overall,
                current_step=message,
                error_message=None,
            )
            progress_db.commit()

    async def run(self, video_id: uuid.UUID, *, reuse_transcript: bool = False) -> None:
        with self._open_session() as db:
            try:
                video = VideoRepository(db).get(video_id)
                if video is None:
                    raise LookupError("Video not found")
                if video.source_type != "upload" and not (
                    video.source_path and Path(video.source_path).is_file()
                ):
                    if not self._source_service or not self._video_service:
                        raise RuntimeError("Video URL source service is not configured")
                    processing = ProcessingRepository(db)
                    processing.update_video(
                        video,
                        status="processing",
                        progress=3,
                        current_step="Đang chuẩn bị nguồn video",
                        error_message=None,
                    )
                    db.commit()
                    acquired = await self._source_service.acquire_url(
                        video.source_type,
                        video.source_url or "",
                        self._settings.STORAGE_ROOT / "videos" / str(video.id),
                        lambda value: self._update_acquisition_progress(video.id, value),
                    )
                    video = VideoRepository(db).get(video_id) or video
                    await self._video_service.attach_acquired_media(
                        db=db,
                        video=video,
                        acquired=acquired,
                    )
                    processing.update_video(
                        video,
                        status="processing",
                        progress=10,
                        current_step="Đã kiểm tra video nguồn",
                        error_message=None,
                    )
                    db.commit()
                if reuse_transcript:
                    await self._pipeline.process(db=db, video_id=video_id, reuse_transcript=True)
                else:
                    await self._pipeline.process(db=db, video_id=video_id)
            except Exception as error:
                if isinstance(error, (VideoSourceError, RuntimeError)):
                    failed_video = VideoRepository(db).get(video_id)
                    if failed_video is not None:
                        ProcessingRepository(db).update_video(
                            failed_video,
                            status="failed",
                            progress=failed_video.overall_progress,
                            current_step="Không thể lấy video nguồn",
                            error_message=(
                                "Không thể lấy video từ liên kết. "
                                "Hãy kiểm tra quyền truy cập hoặc tải tệp lên."
                            ),
                        )
                        db.commit()
                logging.getLogger(__name__).exception(
                    "Background processing failed",
                    extra={"video_id": str(video_id)},
                )

    @staticmethod
    def status_response(video) -> ProcessingStatusResponse:
        subtitle_step_title = (
            "Tạo phụ đề nguồn"
            if any(target.generate_subtitle for target in video.target_languages)
            else "Bỏ qua phụ đề theo lựa chọn"
        )
        if video.source_type == "upload":
            thresholds = [
                ("upload", "Tải video lên hệ thống", 5),
                ("extract", "Tách âm thanh bằng FFmpeg", 15),
                ("transcribe", "Nhận dạng lời nói", 35),
                ("source_subtitle", subtitle_step_title, 45),
            ]
        else:
            thresholds = [
                ("prepare_source", "Chuẩn bị nguồn video", 3),
                ("acquire_source", "Tải video nguồn", 10),
                ("extract", "Tách âm thanh bằng FFmpeg", 15),
                ("transcribe", "Nhận dạng lời nói", 35),
                ("source_subtitle", subtitle_step_title, 45),
            ]
        steps = []
        for index, (key, title, threshold) in enumerate(thresholds):
            if video.overall_progress >= threshold:
                status, progress = "completed", 100
            elif video.status == "failed":
                status, progress = "failed", video.overall_progress
            elif video.status in {"queued", "processing"}:
                previous = 0 if index == 0 else thresholds[index - 1][2]
                if video.overall_progress >= previous:
                    status = "processing"
                    span = threshold - previous
                    progress = min(
                        99,
                        round((video.overall_progress - previous) / span * 100),
                    )
                    if (
                        key == "acquire_source"
                        and video.current_step == "Đang tải video nguồn"
                    ):
                        progress = None
                else:
                    status, progress = "pending", 0
            else:
                status, progress = "pending", 0
            steps.append(
                ProcessingStepResponse(
                    key=key,
                    title=title,
                    status=status,
                    progress=progress,
                )
            )
        return ProcessingStatusResponse(
            video_id=str(video.id),
            title=video.title,
            thumbnail_url=media_url(video.thumbnail_path),
            source_language=video.source_language,
            detected_language=video.detected_language,
            duration_seconds=video.duration_seconds or 0,
            source_type=video.source_type,
            source_platform=video.source_platform,
            status=video.status,
            overall_progress=video.overall_progress,
            current_step=video.current_step,
            error_message=video.error_message,
            updated_at=video.updated_at,
            can_resume=(
                video.status in {"failed", "partially_completed"}
                and bool(video.detected_language and video.transcript_segments)
            ),
            common_steps=steps,
            languages=[
                LanguageProcessingResponse(
                    language_code=target.target_language,
                    status=target.status,
                    progress=target.progress,
                    current_step=target.current_step,
                    error_message=target.error_message,
                )
                for target in video.target_languages
            ],
        )
