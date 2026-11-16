from datetime import datetime
import uuid

from pydantic import BaseModel, Field


class RoomCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    video_id: uuid.UUID


class RoomJoinRequest(BaseModel):
    code: str = Field(min_length=6, max_length=8, pattern=r"^[A-Za-z0-9]+$")


class RoomMemberResponse(BaseModel):
    user_id: str
    display_name: str
    role: str
    is_online: bool


class RoomResponse(BaseModel):
    id: str
    code: str
    name: str
    host_user_id: str
    video_id: str | None
    status: str
    playback_state: dict
    members: list[RoomMemberResponse]
    created_at: datetime
    ended_at: datetime | None = None


class ChatMessageResponse(BaseModel):
    id: str
    user_id: str
    display_name: str
    message: str
    sent_at: datetime
