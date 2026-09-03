import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ProcessingJob, Video, VideoTargetLanguage


class ProcessingRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_job(self, video_id: uuid.UUID) -> ProcessingJob | None:
        return self.db.scalar(
            select(ProcessingJob)
            .where(ProcessingJob.video_id == video_id)
            .order_by(ProcessingJob.created_at.desc(), ProcessingJob.id.desc())
            .limit(1)
        )

    def update_video(
        self,
        video: Video,
        *,
        status: str | None = None,
        progress: int | None = None,
        current_step: str | None = None,
        error_message: str | None = None,
        job: ProcessingJob | None = None,
    ) -> None:
        if status is not None:
            video.status = status
        if progress is not None:
            video.overall_progress = max(0, min(100, progress))
        video.current_step = current_step
        video.error_message = error_message
        job = job or (
            video.processing_jobs[-1]
            if video.processing_jobs
            else self.get_job(video.id)
        )
        if job:
            if status is not None:
                job.status = status
            if progress is not None:
                job.progress = max(0, min(100, progress))
            job.current_step = current_step
            job.error_message = error_message
            if status == "processing" and job.started_at is None:
                job.started_at = datetime.now(timezone.utc)
            if status in {"completed", "partially_completed", "failed"}:
                job.completed_at = datetime.now(timezone.utc)

    @staticmethod
    def update_target(
        target: VideoTargetLanguage,
        *,
        status: str | None = None,
        progress: int | None = None,
        current_step: str | None = None,
        error_message: str | None = None,
    ) -> None:
        if status is not None:
            target.status = status
        if progress is not None:
            target.progress = max(0, min(100, progress))
        target.current_step = current_step
        target.error_message = error_message

    def commit(self) -> None:
        self.db.commit()
