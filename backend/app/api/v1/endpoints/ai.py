import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select, delete
from sqlalchemy.orm import Session

from app.ai.service import AIService, TranscriptContextSegment
from app.api.dependencies import get_ai_service, get_current_user, get_subtitle_service, get_processing_service
from app.api.v1.endpoints.videos import require_video
from app.db.session import get_db
from app.models import AIConversation, AIMessage, AISummary, SubtitleTrack, User
from app.core.config import settings
from app.services.subtitle_service import SubtitleSegment, SubtitleService
from app.application.video.processing_service import ProcessingService
from app.schemas.video import ProcessStartResponse
from app.schemas.ai import (
    AIAnswerResponse,
    AIAskRequest,
    AICorrectionResponse,
    AIEvidenceResponse,
    AISummaryResponse,
)


router = APIRouter(prefix="/videos/{video_id}/ai", tags=["ai"])


def _context(video) -> list[TranscriptContextSegment]:
    segments = [
        TranscriptContextSegment(
            item.segment_index,
            item.start_time,
            item.end_time,
            item.corrected_text or item.text,
        )
        for item in video.transcript_segments
    ]
    if not segments:
        raise HTTPException(status_code=409, detail="Video transcript is not available")
    return segments


def _summary_response(item: AISummary) -> AISummaryResponse:
    return AISummaryResponse(
        id=str(item.id),
        video_id=str(item.video_id),
        summary=item.summary,
        topics=item.topics,
        keywords=item.keywords,
        method="extractive_transcript" if item.model == "extractive_transcript" else "llm",
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


@router.post("/correct", response_model=AICorrectionResponse)
async def correct_transcript(
    video_id: str,
    db: Session = Depends(get_db),
    service: AIService = Depends(get_ai_service),
    subtitles: SubtitleService = Depends(get_subtitle_service),
    current_user: User = Depends(get_current_user),
) -> AICorrectionResponse:
    video = require_video(db, video_id, current_user)
    if video.status in {"queued", "processing"}:
        raise HTTPException(status_code=409, detail="Wait for video processing to finish")
    corrected = await service.correct(_context(video))
    language = video.detected_language or video.source_language
    exported = await subtitles.generate(
        segments=[SubtitleSegment(item.start_time, item.end_time, corrected[item.segment_index])
                  for item in video.transcript_segments],
        language_code=language,
        output_directory=settings.STORAGE_ROOT / "subtitles" / str(video.id) / f"corrected-{uuid.uuid4().hex}",
    )
    for item in video.transcript_segments:
        item.corrected_text = corrected[item.segment_index]
    track = db.scalar(select(SubtitleTrack).where(SubtitleTrack.video_id == video.id, SubtitleTrack.is_original.is_(True)))
    if track is None:
        track = SubtitleTrack(video_id=video.id, language_code=language, is_original=True)
        db.add(track)
    track.srt_path = str(exported.srt_path)
    track.vtt_path = str(exported.vtt_path)
    track.status = "ready"
    db.execute(delete(AISummary).where(AISummary.video_id == video.id))
    db.commit()
    return AICorrectionResponse(video_id=video_id, corrected_segments=len(corrected))


@router.post("/regenerate", response_model=ProcessStartResponse, status_code=202)
async def regenerate_from_corrected_transcript(
    video_id: str, background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    processing: ProcessingService = Depends(get_processing_service),
    current_user: User = Depends(get_current_user),
) -> ProcessStartResponse:
    video = require_video(db, video_id, current_user)
    try:
        processing.queue(db, video.id, reuse_transcript=True)
    except RuntimeError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    background_tasks.add_task(processing.run, video.id, reuse_transcript=True)
    return ProcessStartResponse(video_id=video_id, status="queued", message="Regenerating subtitles, translations and dubbing from the preserved transcript")


@router.post("/summary", response_model=AISummaryResponse)
async def generate_summary(
    video_id: str,
    db: Session = Depends(get_db),
    service: AIService = Depends(get_ai_service),
    current_user: User = Depends(get_current_user),
) -> AISummaryResponse:
    video = require_video(db, video_id, current_user)
    result = await service.summarize(_context(video))
    item = db.scalar(select(AISummary).where(AISummary.video_id == video.id))
    if item is None:
        item = AISummary(video_id=video.id, summary=result.summary)
        db.add(item)
    item.summary = result.summary
    item.model = settings.LLM_MODEL
    item.topics = result.topics
    item.keywords = result.keywords
    db.commit()
    db.refresh(item)
    return _summary_response(item)


@router.get("/summary", response_model=AISummaryResponse)
def get_summary(
    video_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> AISummaryResponse:
    video = require_video(db, video_id, current_user)
    item = db.scalar(select(AISummary).where(AISummary.video_id == video.id))
    if item is None:
        raise HTTPException(status_code=404, detail="AI summary not found")
    return _summary_response(item)


@router.post("/ask", response_model=AIAnswerResponse)
async def ask_video(
    video_id: str,
    request: AIAskRequest,
    db: Session = Depends(get_db),
    service: AIService = Depends(get_ai_service),
    current_user: User = Depends(get_current_user),
) -> AIAnswerResponse:
    video = require_video(db, video_id, current_user)
    conversation = None
    if request.conversation_id:
        try:
            conversation_id = uuid.UUID(request.conversation_id)
        except ValueError as error:
            raise HTTPException(status_code=404, detail="AI conversation not found") from error
        conversation = db.scalar(
            select(AIConversation).where(
                AIConversation.id == conversation_id,
                AIConversation.video_id == video.id,
                AIConversation.user_id == current_user.id,
            )
        )
        if conversation is None:
            raise HTTPException(status_code=404, detail="AI conversation not found")
    result = await service.answer(_context(video), request.question)
    if conversation is None:
        conversation = AIConversation(
            video_id=video.id,
            user_id=current_user.id,
            title=request.question.strip()[:255],
        )
        db.add(conversation)
        db.flush()
    evidence = [
        {
            "segment_id": item.segment_id,
            "start_time": item.start_time,
            "end_time": item.end_time,
            "text": item.text,
        }
        for item in result.evidence
    ]
    db.add_all(
        [
            AIMessage(
                conversation_id=conversation.id,
                role="user",
                content=request.question.strip(),
            ),
            AIMessage(
                conversation_id=conversation.id,
                role="assistant",
                content=result.answer,
                evidence=evidence,
            ),
        ]
    )
    db.commit()
    return AIAnswerResponse(
        conversation_id=str(conversation.id),
        answer=result.answer,
        evidence=[AIEvidenceResponse(**item) for item in evidence],
    )
