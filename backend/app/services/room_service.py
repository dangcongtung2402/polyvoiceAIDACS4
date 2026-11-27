import math
import secrets
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ChatMessage, RoomMember, WatchRoom, Video, VideoProgress, SubtitleTrack
from app.models.watch_room import ROOM_ACTIVE, ROOM_ENDED


ROOM_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


class RoomService:
    @staticmethod
    def _member(db: Session, room_id: uuid.UUID, user_id: uuid.UUID) -> RoomMember | None:
        return db.scalar(
            select(RoomMember).where(
                RoomMember.room_id == room_id,
                RoomMember.user_id == user_id,
                RoomMember.left_at.is_(None),
            )
        )

    def create(
        self,
        db: Session,
        *,
        owner_id: uuid.UUID,
        title: str,
        video_id: uuid.UUID | None = None,
    ) -> WatchRoom:
        clean_title = title.strip()
        if not clean_title or len(clean_title) > 255:
            raise ValueError("Room title is required")
        for _ in range(16):
            code = "".join(secrets.choice(ROOM_CODE_ALPHABET) for _ in range(6))
            if db.scalar(select(WatchRoom.id).where(WatchRoom.code == code)) is None:
                break
        else:
            raise RuntimeError("Unable to allocate a unique room code")
        room = WatchRoom(
            code=code,
            owner_id=owner_id,
            video_id=video_id,
            title=clean_title,
            status=ROOM_ACTIVE,
        )
        db.add(room)
        db.flush()
        db.add(RoomMember(room_id=room.id, user_id=owner_id, role="host", is_online=True))
        db.commit()
        db.refresh(room)
        return room

    def join(self, db: Session, *, code: str, user_id: uuid.UUID, online: bool = True) -> RoomMember:
        room = self.get_by_code(db, code)
        if room is None:
            raise LookupError("Watch room not found")
        if room.status != ROOM_ACTIVE:
            raise RuntimeError("Watch room has ended")
        member = db.scalar(
            select(RoomMember).where(
                RoomMember.room_id == room.id, RoomMember.user_id == user_id
            )
        )
        if member is None:
            member = RoomMember(room_id=room.id, user_id=user_id, is_online=online)
            db.add(member)
        else:
            member.is_online = online
            member.left_at = None
            member.last_seen_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(member)
        return member

    @staticmethod
    def get_by_code(db: Session, code: str) -> WatchRoom | None:
        return db.scalar(select(WatchRoom).where(WatchRoom.code == code.strip().upper()))

    def require_member(
        self, db: Session, room_id: uuid.UUID, user_id: uuid.UUID
    ) -> RoomMember:
        member = self._member(db, room_id, user_id)
        if member is None:
            raise PermissionError("User is not an active room member")
        return member

    def require_active_room(self, db: Session, room_id: uuid.UUID) -> WatchRoom:
        room = db.get(WatchRoom, room_id)
        if room is None:
            raise LookupError("Watch room not found")
        if room.status != ROOM_ACTIVE:
            raise RuntimeError("Watch room has ended")
        return room

    def select_video(
        self,
        db: Session,
        *,
        room_id: uuid.UUID,
        actor_id: uuid.UUID,
        video_id: uuid.UUID,
    ) -> WatchRoom:
        room = db.get(WatchRoom, room_id)
        if room is None:
            raise LookupError("Watch room not found")
        if room.owner_id != actor_id:
            raise PermissionError("Only the room host can select a video")
        room.video_id = video_id
        current = dict(room.playback_state or {})
        room.playback_state = {
            **current,
            "primaryLanguageCode": "off",
            "secondaryLanguageCode": "off",
            "action": "VIDEO_CHANGE",
            "paused": True,
            "position": 0.0,
            "sequence": int(current.get("sequence", 0)) + 1,
            "actor_id": str(actor_id),
            "sent_at": datetime.now(timezone.utc).isoformat(),
        }
        db.commit()
        db.refresh(room)
        return room

    def select_subtitle(self, db: Session, *, room_id: uuid.UUID, actor_id: uuid.UUID,
                        language_code: str, slot: str) -> dict:
        room = db.scalar(select(WatchRoom).where(WatchRoom.id == room_id).with_for_update())
        if room is None:
            raise LookupError("Watch room not found")
        if room.status != ROOM_ACTIVE:
            raise RuntimeError("Watch room has ended")
        self.require_member(db, room_id, actor_id)
        if room.owner_id != actor_id:
            raise PermissionError("Only the host can share subtitle selection")
        if slot not in {"primary", "secondary"}:
            raise ValueError("Invalid subtitle slot")
        if language_code != "off" and db.scalar(select(SubtitleTrack.id).where(
            SubtitleTrack.video_id == room.video_id, SubtitleTrack.language_code == language_code,
            SubtitleTrack.status == "ready")) is None:
            raise ValueError("Subtitle is not available for the selected video")
        state = dict(room.playback_state or {})
        state[f"{slot}LanguageCode"] = language_code
        room.playback_state = state
        db.commit()
        return {key: state[key] for key in ("primaryLanguageCode", "secondaryLanguageCode") if key in state}

    def leave(self, db: Session, *, room_id: uuid.UUID, user_id: uuid.UUID) -> None:
        member = self._member(db, room_id, user_id)
        if member is None:
            return
        member.is_online = False
        member.left_at = datetime.now(timezone.utc)
        member.last_seen_at = member.left_at
        db.commit()

    def leave_and_reassign(
        self,
        db: Session,
        *,
        room_id: uuid.UUID,
        user_id: uuid.UUID,
        connected_user_ids: set[uuid.UUID],
    ) -> uuid.UUID | None:
        room = db.scalar(
            select(WatchRoom).where(WatchRoom.id == room_id).with_for_update()
        )
        if room is None:
            raise LookupError("Watch room not found")
        member = self._member(db, room_id, user_id)
        if member is not None:
            now = datetime.now(timezone.utc)
            member.is_online = False
            member.left_at = now
            member.last_seen_at = now

        connected_user_ids = set(connected_user_ids)
        connected_user_ids.discard(user_id)
        next_host = None
        if not connected_user_ids:
            room.status = ROOM_ENDED
            room.ended_at = datetime.now(timezone.utc)
        elif room.owner_id == user_id:
            candidates = db.scalars(
                select(RoomMember)
                .where(
                    RoomMember.room_id == room_id,
                    RoomMember.user_id.in_(connected_user_ids),
                    RoomMember.left_at.is_(None),
                )
                .order_by(RoomMember.joined_at, RoomMember.id)
            ).all()
            if candidates:
                successor = candidates[0]
                successor.role = "host"
                room.owner_id = successor.user_id
                if member is not None:
                    member.role = "member"
                next_host = successor.user_id
        db.commit()
        return next_host

    def add_message(
        self,
        db: Session,
        *,
        room_id: uuid.UUID,
        user_id: uuid.UUID,
        content: str,
        shared_subtitle: dict | None = None,
    ) -> ChatMessage:
        if self._member(db, room_id, user_id) is None:
            raise PermissionError("Only active room members can send messages")
        clean_content = content.strip()
        if not clean_content or len(clean_content) > 500:
            raise ValueError("Message must contain 1 to 500 characters")
        message = ChatMessage(
            room_id=room_id,
            user_id=user_id,
            content=clean_content,
            shared_subtitle=shared_subtitle,
        )
        db.add(message)
        db.commit()
        db.refresh(message)
        return message

    def update_playback(
        self,
        db: Session,
        *,
        room_id: uuid.UUID,
        actor_id: uuid.UUID,
        action: str,
        position: float,
        sequence: int | None = None,
        allow_member_controls: bool = False,
    ) -> dict:
        room = db.scalar(select(WatchRoom).where(WatchRoom.id == room_id).with_for_update())
        if room is None:
            raise LookupError("Watch room not found")
        member = self._member(db, room_id, actor_id)
        if member is None:
            raise PermissionError("Only active room members can control playback")
        if room.owner_id != actor_id and not allow_member_controls:
            raise PermissionError("Only the room host can control playback")
        normalized_action = action.upper()
        if normalized_action not in {"PLAY", "PAUSE", "SEEK", "SYNC", "VIDEO_CHANGE"}:
            raise ValueError("Unsupported playback action")
        video = db.get(Video, room.video_id) if room.video_id else None
        maximum_position = (
            float(video.duration_seconds) + 1
            if video is not None and video.duration_seconds is not None
            else 86400
        )
        if not math.isfinite(position) or position < 0 or position > maximum_position:
            raise ValueError("Playback position is outside the video duration")
        previous_sequence = int((room.playback_state or {}).get("sequence", 0))
        if sequence is None:
            sequence = previous_sequence + 1
        if sequence <= previous_sequence:
            raise ValueError("Playback sequence is stale")
        previous = room.playback_state or {}
        was_playing = bool(previous.get("playing", not previous.get("paused", True)))
        playing = (
            True
            if normalized_action == "PLAY"
            else False
            if normalized_action in {"PAUSE", "VIDEO_CHANGE"}
            else was_playing
        )
        room.playback_state = {
            "playing": playing,
            "position": float(position),
            "sequence": sequence,
            "updatedAt": int(datetime.now(timezone.utc).timestamp() * 1000),
        }
        if room.video_id:
            progress = db.scalar(select(VideoProgress).where(
                VideoProgress.user_id == actor_id, VideoProgress.video_id == room.video_id))
            if progress is None:
                progress = VideoProgress(user_id=actor_id, video_id=room.video_id)
                db.add(progress)
            progress.position = float(position)
        db.commit()
        return room.playback_state
