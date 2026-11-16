import uuid
import asyncio
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, get_video_service
from app.core.config import settings
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models import ChatMessage, RoomMember, User, Video, WatchRoom
from app.models.watch_room import ROOM_ACTIVE
from app.network.protocol import validate_envelope
from app.schemas.room import (
    ChatMessageResponse,
    RoomCreateRequest,
    RoomJoinRequest,
    RoomMemberResponse,
    RoomResponse,
)
from app.services.room_service import RoomService
from app.schemas.video import VideoResultResponse
from app.application.video.video_service import VideoService


router = APIRouter(prefix="/rooms", tags=["rooms"])
room_service = RoomService()


def _room_response(db: Session, room: WatchRoom) -> RoomResponse:
    rows = db.execute(
        select(RoomMember, User)
        .join(User, User.id == RoomMember.user_id)
        .where(RoomMember.room_id == room.id)
        .order_by(RoomMember.joined_at)
    ).all()
    return RoomResponse(
        id=str(room.id),
        code=room.code,
        name=room.title,
        host_user_id=str(room.owner_id),
        video_id=str(room.video_id) if room.video_id else None,
        status=room.status,
        playback_state=room.playback_state or {},
        members=[
            RoomMemberResponse(
                user_id=str(member.user_id),
                display_name=user.display_name,
                role=member.role,
                is_online=member.is_online,
            )
            for member, user in rows
        ],
        created_at=room.created_at,
        ended_at=room.ended_at,
    )


def _active_room_member(db: Session, room_id: uuid.UUID, user_id: uuid.UUID) -> WatchRoom:
    room = db.get(WatchRoom, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Watch room not found")
    if room.status != ROOM_ACTIVE:
        raise HTTPException(status_code=409, detail="Watch room has ended")
    try:
        room_service.require_member(db, room.id, user_id)
    except PermissionError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    return room


def _video_is_playable(video: Video) -> bool:
    return any(
        track.status == "ready"
        and bool(track.video_path)
        and Path(track.video_path).is_file()
        and Path(track.video_path).stat().st_size > 0
        for track in video.audio_tracks
    )


@router.post("", response_model=RoomResponse, status_code=status.HTTP_201_CREATED)
def create_room(
    request: RoomCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RoomResponse:
    video = db.scalar(
        select(Video).where(
            Video.id == request.video_id, Video.user_id == current_user.id
        )
    )
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    if not _video_is_playable(video):
        raise HTTPException(status_code=409, detail="Video is not ready for playback")
    room = room_service.create(
        db, owner_id=current_user.id, title=request.name, video_id=video.id
    )
    return _room_response(db, room)


@router.post("/join", response_model=RoomResponse)
def join_room(
    request: RoomJoinRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RoomResponse:
    try:
        member = room_service.join(db, code=request.code, user_id=current_user.id, online=False)
    except LookupError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    except RuntimeError as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return _room_response(db, db.get(WatchRoom, member.room_id))


@router.get("/{room_id}", response_model=RoomResponse)
def get_room(
    room_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RoomResponse:
    room = _active_room_member(db, room_id, current_user.id)
    return _room_response(db, room)


@router.get("/{room_id}/members", response_model=list[RoomMemberResponse])
async def list_members(
    room_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[RoomMemberResponse]:
    room = _active_room_member(db, room_id, current_user.id)
    from app.api.v1.endpoints.watch_room_ws import room_connections

    online_ids = await room_connections.members(room_id)
    members = _room_response(db, room).members
    return [
        member.model_copy(update={"is_online": uuid.UUID(member.user_id) in online_ids})
        for member in members
    ]


@router.get("/{room_id}/messages", response_model=list[ChatMessageResponse])
def list_messages(
    room_id: uuid.UUID,
    limit: int = Query(default=50, ge=1, le=50),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ChatMessageResponse]:
    room = _active_room_member(db, room_id, current_user.id)
    rows = db.execute(
        select(ChatMessage, User)
        .join(User, User.id == ChatMessage.user_id)
        .where(ChatMessage.room_id == room.id)
        .order_by(ChatMessage.created_at.desc())
        .limit(limit)
    ).all()
    return [
        ChatMessageResponse(
            id=str(message.id),
            user_id=str(message.user_id),
            display_name=user.display_name,
            message=message.content,
            sent_at=message.created_at,
        )
        for message, user in reversed(rows)
    ]


@router.get("/{room_id}/video", response_model=VideoResultResponse)
def room_video(
    room_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    service: VideoService = Depends(get_video_service),
) -> VideoResultResponse:
    room = _active_room_member(db, room_id, current_user.id)
    video = db.get(Video, room.video_id) if room.video_id else None
    if video is None:
        raise HTTPException(status_code=404, detail="Room has no selected video")
    return service.result_response(video)


@router.post("/{room_id}/leave", status_code=status.HTTP_204_NO_CONTENT)
def leave_room(
    room_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    room = db.get(WatchRoom, room_id)
    if room is None:
        raise HTTPException(status_code=404, detail="Watch room not found")
    known_member = db.scalar(
        select(RoomMember.id).where(
            RoomMember.room_id == room_id,
            RoomMember.user_id == current_user.id,
        )
    )
    if known_member is None:
        raise HTTPException(status_code=403, detail="Room membership required")
    active_member_ids = set(
        db.scalars(
            select(RoomMember.user_id).where(
                RoomMember.room_id == room_id,
                RoomMember.left_at.is_(None),
                RoomMember.is_online.is_(True),
                RoomMember.user_id != current_user.id,
            )
        ).all()
    )
    room_service.leave_and_reassign(
        db,
        room_id=room_id,
        user_id=current_user.id,
        connected_user_ids=active_member_ids,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.websocket("/ws/{code}")
async def room_socket(websocket: WebSocket, code: str, db: Session = Depends(get_db)) -> None:
    """Browser gateway to the same authoritative raw TCP room server as LAN clients."""
    from app.core.security import create_network_ticket
    from app.network.protocol import encode_frame
    from app.network.tls import client_tls_context
    import json

    origin = websocket.headers.get("origin")
    if origin and origin not in settings.cors_origins_list:
        await websocket.close(code=4403, reason="Origin not allowed")
        return
    await websocket.accept()
    writer = None
    tasks = []
    try:
        first = validate_envelope(await asyncio.wait_for(websocket.receive_json(), timeout=10))
        if first["type"] != "AUTH":
            raise ValueError("AUTH must be the first message")
        user_id = decode_access_token(first.get("payload", {}).get("token", ""), settings.SECRET_KEY)
        user = db.get(User, user_id)
        if user is None or not user.is_active:
            raise ValueError("Inactive user")
        db.close()  # Do not hold a database transaction for the socket's lifetime.
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(settings.NETWORK_STATUS_HOST, settings.NETWORK_TCP_PORT,
                ssl=client_tls_context(settings),
                server_hostname=(settings.NETWORK_TLS_SERVER_NAME or settings.NETWORK_STATUS_HOST)
                    if settings.NETWORK_TLS_ENABLED else None), timeout=5)
        writer.write(encode_frame({"version": 1, "type": "AUTH", "payload": {
            "token": create_network_ticket(user_id, settings.SECRET_KEY, 120)}}))
        await writer.drain()

        async def read_tcp():
            header = await reader.readexactly(4)
            size = int.from_bytes(header, "big")
            if not 0 < size <= 1048576:
                raise ValueError("Invalid TCP frame size")
            return validate_envelope(json.loads((await reader.readexactly(size)).decode("utf-8")))

        auth = await asyncio.wait_for(read_tcp(), timeout=10)
        if auth["type"] != "AUTH_OK":
            raise ValueError("Network authentication failed")
        writer.write(encode_frame({"version": 1, "type": "JOIN_ROOM", "payload": {"code": code}}))
        await writer.drain()

        async def browser_to_tcp():
            while True:
                try:
                    envelope = validate_envelope(await websocket.receive_json())
                    if envelope["type"] in {"AUTH", "CREATE_ROOM", "JOIN_ROOM"}:
                        raise ValueError("This connection is scoped to its watch room")
                    writer.write(encode_frame(envelope))
                    await writer.drain()
                except ValueError as error:
                    await websocket.send_json({"version": 1, "type": "ERROR",
                                               "payload": {"message": str(error)}})

        async def tcp_to_browser():
            while True:
                await websocket.send_json(await read_tcp())

        tasks = [asyncio.create_task(browser_to_tcp()), asyncio.create_task(tcp_to_browser())]
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    except WebSocketDisconnect:
        pass
    except (ValueError, asyncio.TimeoutError):
        await websocket.close(code=4401, reason="Invalid authentication or protocol")
    except (OSError, asyncio.IncompleteReadError):
        await websocket.close(code=1013, reason="Network service unavailable; reconnect later")
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        if writer is not None:
            writer.close()
            await writer.wait_closed()
