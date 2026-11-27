import asyncio
import time
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.api.dependencies import get_db
from app.core.config import settings
from app.core.security import decode_access_token
from app.models import RoomMember, User, WatchRoom
from app.models.watch_room import ROOM_ACTIVE
from app.realtime.room_manager import RoomConnectionManager
from app.realtime.room_protocol import parse_client_event, server_event
from app.services.room_service import RoomService


router = APIRouter(prefix="/ws/rooms", tags=["watch-room-websocket"])
room_connections = RoomConnectionManager()
room_service = RoomService()


def _room_state(room: WatchRoom) -> dict:
    state = room.playback_state or {}
    now_ms = int(time.time() * 1000)
    return {
        "videoId": str(room.video_id) if room.video_id else None,
        "playing": bool(state.get("playing", not state.get("paused", True))),
        "position": float(state.get("position", 0)),
        "sequence": int(state.get("sequence", 0)),
        "updatedAt": state.get("updatedAt", now_ms),
        "serverNow": now_ms,
    }


async def _members_event(factory, room_id: uuid.UUID) -> dict:
    online_ids = await room_connections.members(room_id)
    with factory() as db:
        rows = db.execute(
            select(RoomMember, User)
            .join(User, User.id == RoomMember.user_id)
            .where(
                RoomMember.room_id == room_id,
                RoomMember.user_id.in_(online_ids),
                RoomMember.left_at.is_(None),
            )
            .order_by(RoomMember.joined_at)
        ).all()
        members = [
            {
                "userId": str(member.user_id),
                "displayName": user.display_name,
                "role": member.role,
            }
            for member, user in rows
        ]
    return server_event("MEMBERS", room_id, {"members": members})


async def _finalize_departure(factory, room_id: uuid.UUID, user_id: uuid.UUID) -> None:
    connected_user_ids = await room_connections.members(room_id)
    with factory() as lifecycle_db:
        next_host = room_service.leave_and_reassign(
            lifecycle_db,
            room_id=room_id,
            user_id=user_id,
            connected_user_ids=connected_user_ids,
        )
        room = lifecycle_db.get(WatchRoom, room_id)
        ended = room is None or room.status != ROOM_ACTIVE
    if next_host is not None:
        await room_connections.broadcast(
            room_id,
            server_event("HOST_CHANGED", room_id, {"hostUserId": str(next_host)}),
        )
    elif ended:
        await room_connections.broadcast(
            room_id, server_event("ROOM_ENDED", room_id, {})
        )
    await room_connections.broadcast(room_id, await _members_event(factory, room_id))


@router.websocket("/{room_id}")
async def watch_room_socket(
    websocket: WebSocket,
    room_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> None:
    origin = websocket.headers.get("origin")
    if origin and origin not in settings.cors_origins_list:
        await websocket.close(code=4403, reason="Origin not allowed")
        return
    await websocket.accept()
    factory = sessionmaker(bind=db.get_bind(), expire_on_commit=False)
    db.close()
    user_id = None
    explicit_leave = False
    try:
        try:
            event = parse_client_event(
                await asyncio.wait_for(websocket.receive_json(), timeout=10), room_id
            )
        except (ValueError, asyncio.TimeoutError):
            await websocket.close(code=4401, reason="AUTH must be the first valid event")
            return
        if event["type"] != "AUTH":
            await websocket.close(code=4401, reason="AUTH must be the first event")
            return
        token = event["payload"].get("token")
        try:
            user_id = decode_access_token(token if isinstance(token, str) else "", settings.SECRET_KEY)
        except ValueError:
            await websocket.close(code=4401, reason="Invalid authentication")
            return

        with factory() as auth_db:
            user = auth_db.get(User, user_id)
            room = auth_db.get(WatchRoom, room_id)
            if user is None or not user.is_active:
                await websocket.close(code=4401, reason="Inactive user")
                return
            if room is None:
                await websocket.close(code=4404, reason="Watch room not found")
                return
            if room.status != ROOM_ACTIVE:
                await websocket.close(code=4409, reason="Watch room has ended")
                return
            member = room_service._member(auth_db, room_id, user_id)
            if member is None:
                await websocket.close(code=4403, reason="Active membership required")
                return
            member.is_online = True
            member.last_seen_at = datetime.now(timezone.utc)
            auth_db.commit()
            initial_state = _room_state(room)

        await room_connections.connect(room_id, user_id, websocket)
        await websocket.send_json(server_event("ROOM_STATE", room_id, initial_state))
        await room_connections.broadcast(room_id, await _members_event(factory, room_id))

        while True:
            try:
                event = parse_client_event(await websocket.receive_json(), room_id)
                event_type = event["type"]
                if event_type == "AUTH":
                    raise ValueError("AUTH is only allowed as the first event")
                if event_type == "PING":
                    await websocket.send_json(server_event("PONG", room_id, {}))
                    continue
                if event_type == "CHAT":
                    with factory() as message_db:
                        message = room_service.add_message(
                            message_db,
                            room_id=room_id,
                            user_id=user_id,
                            content=event["payload"].get("message", ""),
                        )
                        user = message_db.get(User, user_id)
                        chat = server_event(
                            "CHAT",
                            room_id,
                            {
                                "id": str(message.id),
                                "message": message.content,
                                "displayName": user.display_name,
                                "sentAt": int(message.created_at.timestamp() * 1000),
                            },
                            user_id=user_id,
                        )
                    await room_connections.broadcast(room_id, chat)
                    continue
                if event_type == "LEAVE":
                    explicit_leave = True
                    break
                if event_type in {"PLAY", "PAUSE", "SEEK", "SYNC"}:
                    with factory() as playback_db:
                        state = room_service.update_playback(
                            playback_db,
                            room_id=room_id,
                            actor_id=user_id,
                            action=event_type,
                            allow_member_controls=settings.WATCH_ROOM_SHARED_CONTROLS,
                            position=float(event["payload"].get("position", 0)),
                        )
                    await room_connections.broadcast(
                        room_id,
                        server_event(
                            event_type,
                            room_id,
                            state,
                            user_id=user_id,
                        ),
                    )
                    continue
                await websocket.send_json(
                    server_event("ERROR", room_id, {"message": "Event is not available yet"})
                )
            except (ValueError, PermissionError, LookupError, RuntimeError) as error:
                await websocket.send_json(
                    server_event("ERROR", room_id, {"message": str(error)})
                )
    except WebSocketDisconnect:
        pass
    finally:
        if user_id is not None:
            last_connection = await room_connections.disconnect(room_id, user_id, websocket)
            if explicit_leave:
                await _finalize_departure(factory, room_id, user_id)
            elif last_connection:
                await room_connections.broadcast(
                    room_id, await _members_event(factory, room_id)
                )
                await room_connections.schedule_grace_cancel(
                    room_id,
                    user_id,
                    lambda: _finalize_departure(factory, room_id, user_id),
                )
