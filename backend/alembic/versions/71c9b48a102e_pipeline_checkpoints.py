"""Persist n8n pipeline checkpoints.

Revision ID: 71c9b48a102e
Revises: e8f4c6a1b3d2
"""
from alembic import op
import sqlalchemy as sa

revision = "71c9b48a102e"
down_revision = "e8f4c6a1b3d2"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("pipeline_checkpoints",
        sa.Column("video_id", sa.Uuid(), sa.ForeignKey("videos.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False))


def downgrade():
    op.drop_table("pipeline_checkpoints")
