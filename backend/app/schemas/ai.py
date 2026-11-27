from datetime import datetime

from pydantic import BaseModel, Field


class AISummaryResponse(BaseModel):
    id: str
    video_id: str
    summary: str
    topics: list[str]
    keywords: list[str]
    method: str = "llm"
    created_at: datetime
    updated_at: datetime


class AICorrectionResponse(BaseModel):
    video_id: str
    corrected_segments: int


class AIAskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    conversation_id: str | None = None


class AIEvidenceResponse(BaseModel):
    segment_id: int
    start_time: float
    end_time: float
    text: str


class AIAnswerResponse(BaseModel):
    conversation_id: str
    answer: str
    evidence: list[AIEvidenceResponse]
