"""complete video processing schema

Revision ID: 9bf0e2c6231e
Revises: b55c0e94f609
Create Date: 2026-09-02
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "9bf0e2c6231e"
down_revision: Union[str, Sequence[str], None] = "b55c0e94f609"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Preserve existing segment data while adopting the required table names.
    op.rename_table("transcript_segments", "transcripts")
    op.rename_table("translated_segments", "translations")
    op.execute(
        "ALTER INDEX ix_transcript_segments_video_id "
        "RENAME TO ix_transcripts_video_id"
    )
    op.execute(
        "ALTER INDEX ix_translated_segments_target_language_id "
        "RENAME TO ix_translations_target_language_id"
    )
    op.execute(
        "ALTER INDEX ix_translated_segments_transcript_segment_id "
        "RENAME TO ix_translations_transcript_segment_id"
    )
    op.execute(
        "ALTER TABLE transcripts RENAME CONSTRAINT uq_transcript_video_index "
        "TO uq_transcripts_video_index"
    )
    op.execute(
        "ALTER TABLE translations RENAME CONSTRAINT uq_translation_target_index "
        "TO uq_translations_target_index"
    )

    op.add_column(
        "video_target_languages",
        sa.Column("generate_subtitle", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.add_column(
        "video_target_languages",
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "video_target_languages",
        sa.Column("current_step", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "video_target_languages", sa.Column("error_message", sa.Text(), nullable=True)
    )

    op.add_column(
        "videos",
        sa.Column(
            "source_language", sa.String(length=16), nullable=False, server_default="auto"
        ),
    )
    op.alter_column("videos", "duration", new_column_name="duration_seconds")
    op.add_column(
        "videos", sa.Column("file_size", sa.BigInteger(), nullable=False, server_default="0")
    )
    op.add_column("videos", sa.Column("width", sa.Integer(), nullable=True))
    op.add_column("videos", sa.Column("height", sa.Integer(), nullable=True))
    op.add_column("videos", sa.Column("codec", sa.String(length=64), nullable=True))
    op.add_column("videos", sa.Column("fps", sa.Float(), nullable=True))
    op.add_column("videos", sa.Column("thumbnail_path", sa.Text(), nullable=True))
    op.add_column(
        "videos",
        sa.Column("overall_progress", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column("videos", sa.Column("current_step", sa.String(length=255), nullable=True))
    op.add_column("videos", sa.Column("error_message", sa.Text(), nullable=True))
    op.add_column(
        "videos",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    op.create_table(
        "processing_jobs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("video_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=False),
        sa.Column("current_step", sa.String(length=255), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["video_id"], ["videos.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_processing_jobs_video_id", "processing_jobs", ["video_id"], unique=True
    )

    op.create_table(
        "audio_tracks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("video_id", sa.Uuid(), nullable=False),
        sa.Column("target_language_id", sa.Uuid(), nullable=True),
        sa.Column("language_code", sa.String(length=16), nullable=False),
        sa.Column("is_original", sa.Boolean(), nullable=False),
        sa.Column("voice_provider", sa.String(length=64), nullable=True),
        sa.Column("voice_id", sa.String(length=200), nullable=True),
        sa.Column("voice_display_name", sa.String(length=200), nullable=True),
        sa.Column("audio_path", sa.Text(), nullable=True),
        sa.Column("video_path", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(
            ["target_language_id"], ["video_target_languages.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["video_id"], ["videos.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audio_tracks_video_id", "audio_tracks", ["video_id"])

    op.create_table(
        "subtitle_tracks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("video_id", sa.Uuid(), nullable=False),
        sa.Column("target_language_id", sa.Uuid(), nullable=True),
        sa.Column("language_code", sa.String(length=16), nullable=False),
        sa.Column("is_original", sa.Boolean(), nullable=False),
        sa.Column("srt_path", sa.Text(), nullable=False),
        sa.Column("vtt_path", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(
            ["target_language_id"], ["video_target_languages.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["video_id"], ["videos.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_subtitle_tracks_video_id", "subtitle_tracks", ["video_id"])


def downgrade() -> None:
    op.drop_index("ix_subtitle_tracks_video_id", table_name="subtitle_tracks")
    op.drop_table("subtitle_tracks")
    op.drop_index("ix_audio_tracks_video_id", table_name="audio_tracks")
    op.drop_table("audio_tracks")
    op.drop_index("ix_processing_jobs_video_id", table_name="processing_jobs")
    op.drop_table("processing_jobs")

    for column in (
        "updated_at",
        "error_message",
        "current_step",
        "overall_progress",
        "thumbnail_path",
        "fps",
        "codec",
        "height",
        "width",
        "file_size",
    ):
        op.drop_column("videos", column)
    op.alter_column("videos", "duration_seconds", new_column_name="duration")
    op.drop_column("videos", "source_language")

    for column in ("error_message", "current_step", "progress", "generate_subtitle"):
        op.drop_column("video_target_languages", column)

    op.execute(
        "ALTER TABLE translations RENAME CONSTRAINT uq_translations_target_index "
        "TO uq_translation_target_index"
    )
    op.execute(
        "ALTER TABLE transcripts RENAME CONSTRAINT uq_transcripts_video_index "
        "TO uq_transcript_video_index"
    )
    op.execute(
        "ALTER INDEX ix_translations_transcript_segment_id "
        "RENAME TO ix_translated_segments_transcript_segment_id"
    )
    op.execute(
        "ALTER INDEX ix_translations_target_language_id "
        "RENAME TO ix_translated_segments_target_language_id"
    )
    op.execute(
        "ALTER INDEX ix_transcripts_video_id "
        "RENAME TO ix_transcript_segments_video_id"
    )
    op.rename_table("translations", "translated_segments")
    op.rename_table("transcripts", "transcript_segments")
