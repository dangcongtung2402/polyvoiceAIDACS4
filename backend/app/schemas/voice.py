from pydantic import BaseModel, Field


class VoiceResponse(BaseModel):
    id: str
    language_code: str
    locale: str
    display_name: str
    gender: str
    provider: str
    recommended: bool


class VoicePreviewRequest(BaseModel):
    language_code: str = Field(min_length=2, max_length=16)
    voice_id: str = Field(min_length=1, max_length=200)
    rate: int = Field(default=0, ge=-20, le=20)


class VoicePreviewResponse(BaseModel):
    voice_id: str
    preview_url: str
