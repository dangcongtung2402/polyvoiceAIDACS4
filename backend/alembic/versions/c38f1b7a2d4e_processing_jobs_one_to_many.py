"""allow processing job history per video

Revision ID: c38f1b7a2d4e
Revises: 9bf0e2c6231e
Create Date: 2026-09-02
"""
from typing import Sequence, Union

from alembic import op


revision: str = "c38f1b7a2d4e"
down_revision: Union[str, Sequence[str], None] = "9bf0e2c6231e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_index("ix_processing_jobs_video_id", table_name="processing_jobs")
    op.create_index(
        "ix_processing_jobs_video_id",
        "processing_jobs",
        ["video_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_processing_jobs_video_id", table_name="processing_jobs")
    op.create_index(
        "ix_processing_jobs_video_id",
        "processing_jobs",
        ["video_id"],
        unique=True,
    )
