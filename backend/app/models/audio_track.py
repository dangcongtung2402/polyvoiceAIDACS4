import uuid

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class AudioTrack(Base):
    __tablename__ = "audio_tracks"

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
    voice_provider: Mapped[str | None] = mapped_column(String(64), nullable=True)
    voice_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    voice_display_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    audio_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    video_path: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(32), default="ready")

    video = relationship("Video", back_populates="audio_tracks")
