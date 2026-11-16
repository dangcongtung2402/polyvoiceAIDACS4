import uuid
from datetime import datetime, timezone

from sqlalchemy import select

from app.core.config import Settings
from app.core.security import decode_network_ticket
from app.db.session import SessionLocal
from app.models import RoomMember, User, Video, WatchRoom
from app.network.tcp_server import ClientSession, TCPServer
from app.services.room_service import RoomService


class NetworkApplication:
    def __init__(self, settings: Settings, *, session_factory=SessionLocal) -> None:
        self._settings = settings
        self._rooms = RoomService()
        self._session_factory = session_factory
        self._server = None
        self.playback_broadcast = None

    async def apply_udp(self, session, value, server):
        with self._session_factory() as db:
            state = self._rooms.update_playback(
                db, room_id=self._uuid(session.room_id, "room id"),
                actor_id=self._uuid(session.user_id, "user id"),
                action=value["action"], position=float(value["position"]))
        legacy_state = {
            **state,
            "action": value["action"],
            "paused": not state["playing"],
            "sent_at": datetime.fromtimestamp(
                state["updatedAt"] / 1000, tz=timezone.utc
            ).isoformat(),
        }
        await server.broadcast(session.room_id, {"version": 1, "type": "PLAYBACK", "payload": legacy_state})
        return legacy_state

    def authenticate(self, token: str) -> str | None:
        try:
            user_id = decode_network_ticket(token, self._settings.SECRET_KEY)
        except ValueError:
            return None
        with self._session_factory() as db:
            user = db.get(User, user_id)
            return str(user.id) if user and user.is_active else None

    @staticmethod
    def _uuid(value: str, label: str) -> uuid.UUID:
        try:
            return uuid.UUID(value)
        except (ValueError, TypeError) as error:
            raise ValueError(f"Invalid {label}") from error

    async def _presence(self, room_id: str, server: TCPServer) -> None:
        users = sorted({item.user_id for item in server.sessions_in_room(room_id)})
        await server.broadcast(
            room_id,
            {"version": 1, "type": "ROOM_USERS", "payload": {"userIds": users}},
        )

    async def on_disconnect(self, session: ClientSession) -> None:
        if not session.room_id:
            return
        if self._server and any(item.user_id == session.user_id
                               for item in self._server.sessions_in_room(session.room_id)):
            return
        with self._session_factory() as db:
            member = db.scalar(select(RoomMember).where(
                RoomMember.room_id == self._uuid(session.room_id, "room id"),
                RoomMember.user_id == self._uuid(session.user_id, "user id")))
            if member:
                member.is_online = False
                db.commit()
        if self._server:
            await self._presence(session.room_id, self._server)

    async def handle(self, session: ClientSession, envelope: dict, server: TCPServer) -> None:
        message_type = envelope["type"]
        self._server = server
        payload = envelope.get("payload", {})
        user_id = self._uuid(session.user_id, "user id")
        if message_type == "LOGOUT":
            await server.send(session.id, {"version": 1, "type": "LOGOUT_OK", "payload": {}})
            session.writer.close()
            return
        if message_type == "PING":
            await server.send(session.id, {"version": 1, "type": "PONG", "payload": {}})
            return
        with self._session_factory() as db:
            if message_type == "CREATE_ROOM":
                video_id = payload.get("videoId")
                parsed_video_id = self._uuid(video_id, "video id") if video_id else None
                if parsed_video_id is not None:
                    video = db.scalar(
                        select(Video).where(Video.id == parsed_video_id, Video.user_id == user_id)
                    )
                    if video is None:
                        raise PermissionError("Video is not available to this user")
                room = self._rooms.create(
                    db,
                    owner_id=user_id,
                    title=str(payload.get("title", "Watch Room")),
                    video_id=parsed_video_id,
                )
                session.room_id = str(room.id)
                await server.send(
                    session.id,
                    {
                        "version": 1,
                        "type": "ROOM_CREATED",
                        "payload": {"roomId": str(room.id), "code": room.code},
                    },
                )
                return
            if message_type == "JOIN_ROOM":
                if session.room_id:
                    previous_room = session.room_id
                    session.room_id = None
                    if not any(item.user_id == session.user_id for item in server.sessions_in_room(previous_room)):
                        self._rooms.leave(db, room_id=self._uuid(previous_room, "room id"), user_id=user_id)
                    await self._presence(previous_room, server)
                member = self._rooms.join(db, code=str(payload.get("code", "")), user_id=user_id)
                room = db.get(WatchRoom, member.room_id)
                session.room_id = str(room.id)
                await server.send(
                    session.id,
                    {
                        "version": 1,
                        "type": "ROOM_JOINED",
                        "payload": {
                            "id": str(room.id), "code": room.code,
                            "title": room.title, "owner_id": str(room.owner_id),
                            "video_id": str(room.video_id) if room.video_id else None,
                            "playback_state": room.playback_state or {},
                        },
                    },
                )
                await self._presence(session.room_id, server)
                return
            if not session.room_id:
                raise PermissionError("Join a room before sending this command")
            room_id = self._uuid(session.room_id, "room id")
            self._rooms.require_member(db, room_id, user_id)
            if message_type == "LEAVE_ROOM":
                old_room_id = session.room_id
                session.room_id = None
                if not any(item.user_id == session.user_id for item in server.sessions_in_room(old_room_id)):
                    self._rooms.leave(db, room_id=room_id, user_id=user_id)
                await server.send(session.id, {"version": 1, "type": "ROOM_LEFT", "payload": {}})
                await self._presence(old_room_id, server)
            elif message_type == "CHAT":
                message = self._rooms.add_message(
                    db,
                    room_id=room_id,
                    user_id=user_id,
                    content=str(payload.get("message", "")),
                    shared_subtitle=payload.get("sharedSubtitle"),
                )
                await server.broadcast(
                    session.room_id,
                    {
                        "version": 1,
                        "type": "CHAT",
                        "payload": {
                            "id": str(message.id),
                            "userId": session.user_id,
                            "displayName": db.get(User, user_id).display_name,
                            "message": message.content,
                            "sharedSubtitle": message.shared_subtitle,
                            "sentAt": message.created_at.isoformat(),
                        },
                    },
                )
            elif message_type in {"PLAY", "PAUSE", "SEEK"}:
                state = self._rooms.update_playback(
                    db,
                    room_id=room_id,
                    actor_id=user_id,
                    action=message_type,
                    position=float(payload.get("position", 0)),
                )
                await server.broadcast(
                    session.room_id,
                    {"version": 1, "type": "PLAYBACK", "payload": state},
                )
                if self.playback_broadcast:
                    self.playback_broadcast(session.room_id, state)
            elif message_type == "VIDEO_SELECTED":
                video_id = self._uuid(payload.get("videoId"), "video id")
                video = db.scalar(select(Video).where(Video.id == video_id, Video.user_id == user_id))
                if video is None:
                    raise PermissionError("Video is not available to this user")
                room = self._rooms.select_video(
                    db, room_id=room_id, actor_id=user_id, video_id=video_id
                )
                await server.broadcast(
                    session.room_id,
                    {
                        "version": 1,
                        "type": "VIDEO_SELECTED",
                        "payload": {"videoId": str(room.video_id), "playback": room.playback_state},
                    },
                )
            elif message_type == "SUBTITLE_SELECTED":
                selection = self._rooms.select_subtitle(db, room_id=room_id, actor_id=user_id,
                    language_code=str(payload.get("languageCode", "off")),
                    slot=str(payload.get("slot", "primary")))
                await server.broadcast(
                    session.room_id,
                    {
                        "version": 1,
                        "type": "SUBTITLE_SELECTED",
                        "payload": {
                            **selection,
                            "languageCode": str(payload.get("languageCode", "off")),
                            "userId": session.user_id,
                        },
                    },
                )
            elif message_type == "ROOM_USERS":
                await self._presence(session.room_id, server)
            else:
                raise ValueError(f"Unsupported command: {message_type}")
