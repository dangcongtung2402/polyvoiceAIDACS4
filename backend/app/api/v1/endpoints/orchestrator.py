import uuid
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field, field_validator
from app.core.language_config import normalize_language
from sqlalchemy.orm import Session

from app.api.dependencies import (get_current_user, get_db, get_n8n_pipeline_service, get_processing_service, bearer_scheme)
from app.api.v1.endpoints.videos import require_video
from app.application.video.dubbing.n8n_pipeline_service import checkpoint, save
from app.core.config import settings
from app.core.security import _decode_token
from app.models import PipelineCheckpoint, ProcessingJob, Video
from app.repositories import ProcessingRepository

router = APIRouter(tags=["orchestrator"])


class StageRequest(BaseModel):
    video_id: uuid.UUID
    task_id: uuid.UUID
    duration_sec: float = Field(gt=0, le=86400, allow_inf_nan=False)
    source_lang: str
    target_lang: str = Field(min_length=2, max_length=16)
    TRANSID: str = ""
    TIMESTAMP: str = ""
    pipeline_token: str = ""
    model_config = {"extra": "allow"}

    @field_validator("source_lang", "target_lang")
    @classmethod
    def validate_language(cls, value, info):
        return normalize_language(value, allow_auto=info.field_name == "source_lang")


@router.post("/orchestrator/stages/{stage}")
async def execute_stage(stage: Literal["stt", "translate", "summary", "payload"], request: StageRequest,
                        db: Session = Depends(get_db), credentials=Depends(bearer_scheme),
                        service=Depends(get_n8n_pipeline_service)):
    try:
        task_id = _decode_token(credentials.credentials if credentials else "", settings.SECRET_KEY, "pipeline")
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid pipeline capability") from None
    job = db.get(ProcessingJob, task_id)
    if job is None or job.id != request.task_id or job.video_id != request.video_id or job.status not in {"queued", "processing"}:
        raise HTTPException(status_code=403, detail="Pipeline task does not match the capability")
    latest = ProcessingRepository(db).get_job(job.video_id)
    if latest.id != job.id:
        raise HTTPException(status_code=409, detail="Pipeline task has been superseded")
    video = db.get(Video, request.video_id)
    try:
        return await service.stage(stage, db, video, request.model_dump(mode="json"))
    except Exception as error:
        db.rollback()
        state = db.get(PipelineCheckpoint, video.id)
        if state:
            save(db, state, last_error=str(error), failed_stage=stage)
        raise


@router.post("/videos/{video_id}/simulate-error")
def simulate_failure(video_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    if not settings.N8N_ENABLED:
        raise HTTPException(status_code=409, detail="Bật N8N_ENABLED để kiểm thử pipeline n8n")
    video = require_video(db, video_id, user)
    if video.status == "completed":
        raise HTTPException(status_code=409, detail="Chọn video chưa hoàn tất để kiểm thử")
    state = checkpoint(db, video)
    if state.data.get("translations"):
        raise HTTPException(status_code=409, detail="Bước 3 đã hoàn tất")
    save(db, state, simulate_step3=True)
    return {"message": "Đã bật giả lập lỗi bước 3"}


@router.post("/videos/{video_id}/resume", status_code=202)
async def resume(video_id: str, background: BackgroundTasks, db: Session = Depends(get_db),
                 user=Depends(get_current_user), service=Depends(get_processing_service)):
    video = require_video(db, video_id, user)
    if video.status not in {"failed", "partially_completed"}:
        raise HTTPException(status_code=409, detail="Chỉ phục hồi tác vụ đã thất bại")
    state = db.get(PipelineCheckpoint, video.id)
    if state:
        save(db, state, simulate_step3=False, last_error=None, failed_stage=None)
    try:
        service.queue(db, video.id, reuse_transcript=bool(video.transcript_segments))
    except RuntimeError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    background.add_task(service.run, video.id, reuse_transcript=bool(video.transcript_segments))
    return {"video_id": video_id, "status": "queued"}


@router.get("/videos/{video_id}/transcript")
def transcript(video_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    video = require_video(db, video_id, user)
    return [{"segment_index": s.segment_index, "start_time": s.start_time, "end_time": s.end_time,
             "text": s.corrected_text or s.text} for s in video.transcript_segments]


@router.get("/videos/{video_id}/transcript.txt", response_class=PlainTextResponse)
def export_transcript(video_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    items = transcript(video_id, db, user)
    return PlainTextResponse("\n".join(f'[{int(s["start_time"]) // 60:02d}:{int(s["start_time"]) % 60:02d}] {s["text"]}' for s in items),
                             headers={"Content-Disposition": 'attachment; filename="transcript.txt"'})
