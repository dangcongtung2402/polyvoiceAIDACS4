import uuid
import logging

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
from app.services.dubbing import DubbingPipelineService
from app.utils.file_utils import media_url


class ProcessingService:
    def __init__(self, pipeline: DubbingPipelineService, settings: Settings) -> None:
        self._pipeline = pipeline
        self._settings = settings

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

    def queue(self, db: Session, video_id: uuid.UUID) -> None:
        video = VideoRepository(db).get_for_update(video_id)
        if video is None:
            raise LookupError("Video not found")
        if video.status in {"queued", "processing"}:
            raise RuntimeError("Video is already being processed")
        if video.status == "completed":
            raise RuntimeError("Video processing has already completed")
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

        repository.update_video(
            video,
            status="queued",
            progress=5,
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

    async def run(self, video_id: uuid.UUID) -> None:
        with SessionLocal() as db:
            try:
                await self._pipeline.process(db=db, video_id=video_id)
            except Exception:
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
        thresholds = [
            ("upload", "Tải video lên hệ thống", 5),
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
            status=video.status,
            overall_progress=video.overall_progress,
            current_step=video.current_step,
            error_message=video.error_message,
            updated_at=video.updated_at,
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
