from dataclasses import asdict

from fastapi import APIRouter, Depends, Query

from app.api.dependencies import get_tts_service, get_voice_service
from app.schemas.voice import (
    VoicePreviewRequest,
    VoicePreviewResponse,
    VoiceResponse,
)
from app.services.tts import TTSService, VoiceService
from app.utils.file_utils import media_url


router = APIRouter(prefix="/voices", tags=["voices"])


@router.get("", response_model=list[VoiceResponse])
async def list_voices(
    language: str | None = Query(default=None, min_length=2, max_length=16),
    service: VoiceService = Depends(get_voice_service),
) -> list[dict]:
    voices = await service.list_voices(language)
    return [asdict(voice) for voice in voices]


@router.post("/preview", response_model=VoicePreviewResponse)
async def preview_voice(
    request: VoicePreviewRequest,
    service: TTSService = Depends(get_tts_service),
) -> VoicePreviewResponse:
    path = await service.create_preview(
        language_code=request.language_code,
        voice_id=request.voice_id,
        rate=request.rate,
    )
    return VoicePreviewResponse(
        voice_id=request.voice_id,
        preview_url=media_url(path),
    )
