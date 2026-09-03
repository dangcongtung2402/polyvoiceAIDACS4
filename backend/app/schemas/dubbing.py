import json

from pydantic import BaseModel, Field, TypeAdapter, field_validator

from app.core.language_config import normalize_language


class TargetLanguageRequest(BaseModel):
    language_code: str = Field(min_length=2, max_length=16)
    voice_id: str | None = Field(default=None, min_length=1, max_length=200)
    speech_rate: int = Field(default=0, ge=-20, le=20)
    generate_subtitle: bool = True

    @field_validator("language_code")
    @classmethod
    def normalize_language(cls, value: str) -> str:
        return normalize_language(value)


class TargetOutputResponse(BaseModel):
    language_code: str
    voice_id: str
    dubbed_audio_url: str
    output_video_url: str


class DubbingResponse(BaseModel):
    video_id: str
    detected_language: str
    segment_count: int
    outputs: list[TargetOutputResponse]


def parse_targets(raw_targets: str) -> list[TargetLanguageRequest]:
    try:
        data = json.loads(raw_targets)
    except json.JSONDecodeError as error:
        raise ValueError("Targets must be valid JSON") from error
    targets = TypeAdapter(list[TargetLanguageRequest]).validate_python(data)
    if not targets:
        raise ValueError("At least one target language is required")
    language_codes = [item.language_code for item in targets]
    if len(set(language_codes)) != len(language_codes):
        raise ValueError("Each target language may only be selected once")
    if len(targets) > 1:
        raise ValueError("Only one target language can be processed per video")
    return targets
