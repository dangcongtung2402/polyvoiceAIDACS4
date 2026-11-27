from fastapi import APIRouter, Depends

from app.api.dependencies import get_current_user, get_db
from app.models import User, Video, VideoTargetLanguage, WatchRoom
from app.models.watch_room import ROOM_ACTIVE
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.schemas.auth import UserResponse
from app.services.auth_service import AuthService


router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserResponse)
def current_user(user: User = Depends(get_current_user)) -> UserResponse:
    return AuthService.user_response(user)


@router.get("/me/statistics")
def statistics(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    count, source_bytes = db.execute(select(func.count(Video.id), func.coalesce(func.sum(Video.file_size), 0))
                                    .where(Video.user_id == user.id)).one()
    languages = db.scalar(select(func.count(func.distinct(VideoTargetLanguage.target_language)))
                          .join(Video, Video.id == VideoTargetLanguage.video_id).where(Video.user_id == user.id))
    rooms = db.scalar(select(func.count(WatchRoom.id)).where(WatchRoom.owner_id == user.id, WatchRoom.status == ROOM_ACTIVE))
    recent = db.execute(select(Video.id, Video.title, Video.status).where(Video.user_id == user.id)
                        .order_by(Video.created_at.desc()).limit(3)).all()
    return {"video_count": count, "active_rooms": rooms, "language_count": languages, "source_bytes": source_bytes,
            "recent_videos": [{"id": str(row.id), "title": row.title, "status": row.status} for row in recent]}
