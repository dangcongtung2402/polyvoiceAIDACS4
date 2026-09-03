import uuid

from sqlalchemy import Float, ForeignKey, Integer, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class TranslatedSegment(Base):
    __tablename__ = "translations"
    __table_args__ = (
        UniqueConstraint(
            "target_language_id",
            "segment_index",
            name="uq_translations_target_index",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    target_language_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("video_target_languages.id", ondelete="CASCADE"),
        index=True,
    )
    transcript_segment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("transcripts.id", ondelete="CASCADE"),
        index=True,
    )
    segment_index: Mapped[int] = mapped_column(Integer)
    start_time: Mapped[float] = mapped_column(Float)
    end_time: Mapped[float] = mapped_column(Float)
    translated_text: Mapped[str] = mapped_column(Text)
    tts_audio_path: Mapped[str | None] = mapped_column(Text, nullable=True)

    target_language = relationship(
        "VideoTargetLanguage", back_populates="translated_segments"
    )
    transcript_segment = relationship(
        "TranscriptSegmentModel", back_populates="translations"
    )
