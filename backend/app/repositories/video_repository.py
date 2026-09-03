import uuid

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, selectinload

from app.models import Video


class VideoRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    @staticmethod
    def _with_relationships(statement: Select) -> Select:
        return statement.options(
            selectinload(Video.target_languages),
            selectinload(Video.audio_tracks),
            selectinload(Video.subtitle_tracks),
            selectinload(Video.processing_jobs),
        )

    def get(self, video_id: uuid.UUID, *, user_id: uuid.UUID | None = None) -> Video | None:
        filters = [Video.id == video_id]
        if user_id is not None:
            filters.append(Video.user_id == user_id)
        statement = self._with_relationships(
            select(Video).where(*filters)
        )
        return self.db.scalar(statement)

    def get_for_update(self, video_id: uuid.UUID) -> Video | None:
        statement = self._with_relationships(
            select(Video).where(Video.id == video_id).with_for_update()
        )
        return self.db.scalar(statement)

    def list(
        self,
        *,
        user_id: uuid.UUID | None = None,
        search: str | None = None,
        status: str | None = None,
    ) -> list[Video]:
        statement = select(Video)
        if user_id is not None:
            statement = statement.where(Video.user_id == user_id)
        if search:
            statement = statement.where(
                func.lower(Video.title).contains(search.strip().lower())
            )
        if status:
            statement = statement.where(Video.status == status)
        statement = self._with_relationships(
            statement.order_by(Video.created_at.desc())
        )
        return list(self.db.scalars(statement).unique())

    def add(self, video: Video) -> Video:
        self.db.add(video)
        self.db.flush()
        return video

    def commit(self) -> None:
        self.db.commit()

    def refresh(self, video: Video) -> None:
        self.db.refresh(video)

    def delete(self, video: Video) -> None:
        self.db.delete(video)
        self.db.commit()
