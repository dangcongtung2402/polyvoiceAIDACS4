"""add video source metadata

Revision ID: d4e9b2a7c1f6
Revises: a2b8c5d3e1f4
Create Date: 2026-10-04
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d4e9b2a7c1f6"
down_revision: Union[str, Sequence[str], None] = "a2b8c5d3e1f4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "videos",
        sa.Column(
            "source_type",
            sa.String(length=16),
            server_default="upload",
            nullable=False,
        ),
    )
    op.add_column("videos", sa.Column("source_url", sa.Text(), nullable=True))
    op.add_column(
        "videos", sa.Column("source_platform", sa.String(length=64), nullable=True)
    )
    op.create_check_constraint(
        "ck_videos_source_type",
        "videos",
        "source_type IN ('upload', 'youtube', 'url')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_videos_source_type", "videos", type_="check")
    op.drop_column("videos", "source_platform")
    op.drop_column("videos", "source_url")
    op.drop_column("videos", "source_type")
