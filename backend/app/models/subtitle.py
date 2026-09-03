import uuid

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class SubtitleTrack(Base):
    __tablename__ = "subtitle_tracks"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    video_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("videos.id", ondelete="CASCADE"), index=True
    )
    target_language_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("video_target_languages.id", ondelete="CASCADE"),
        nullable=True,
    )
    language_code: Mapped[str] = mapped_column(String(16))
    is_original: Mapped[bool] = mapped_column(Boolean, default=False)
    srt_path: Mapped[str] = mapped_column(Text)
    vtt_path: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), default="ready")

    video = relationship("Video", back_populates="subtitle_tracks")
