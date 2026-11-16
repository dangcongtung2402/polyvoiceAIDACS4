from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.dubbing import TargetLanguageRequest


class VideoUrlAnalyzeRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2048)


class VideoUrlAnalyzeResponse(BaseModel):
    source_type: Literal["youtube"]
    source_platform: str
    source_url: str
    title: str
    duration_seconds: float | None
    thumbnail_url: str | None
    has_video: bool
    has_audio: bool
    available: bool = True


class VideoUrlCreateRequest(BaseModel):
    url: str = Field(min_length=1, max_length=2048)
    title: str = Field(min_length=1, max_length=255)
    source_language: str = Field(default="auto", min_length=2, max_length=16)
    targets: list[TargetLanguageRequest] = Field(min_length=1, max_length=1)
    generate_subtitles: bool = True
    rights_confirmed: Literal[True]
