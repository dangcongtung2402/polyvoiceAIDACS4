import uuid

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class VideoTargetLanguage(Base):
    __tablename__ = "video_target_languages"
    __table_args__ = (
        UniqueConstraint("video_id", "target_language", name="uq_video_target_language"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    video_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("videos.id", ondelete="CASCADE"),
        index=True,
    )
    target_language: Mapped[str] = mapped_column(String(16))
    voice_provider: Mapped[str] = mapped_column(
        String(64), default="azure-speech"
    )
    voice_id: Mapped[str] = mapped_column(String(200))
    voice_display_name: Mapped[str] = mapped_column(String(200))
    speech_rate: Mapped[int] = mapped_column(Integer, default=0)
    generate_subtitle: Mapped[bool] = mapped_column(default=True)
    status: Mapped[str] = mapped_column(String(32), default="pending")
    progress: Mapped[int] = mapped_column(Integer, default=0)
    current_step: Mapped[str | None] = mapped_column(String(255), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    dubbed_audio_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_video_path: Mapped[str | None] = mapped_column(Text, nullable=True)

    video = relationship("Video", back_populates="target_languages")
    translated_segments = relationship(
        "TranslatedSegment",
        back_populates="target_language",
        cascade="all, delete-orphan",
        order_by="TranslatedSegment.segment_index",
    )
