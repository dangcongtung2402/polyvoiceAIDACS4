"""add user accounts and video ownership

Revision ID: e6a4c91d2f70
Revises: c38f1b7a2d4e
Create Date: 2026-09-02
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e6a4c91d2f70"
down_revision: Union[str, Sequence[str], None] = "c38f1b7a2d4e"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("display_name", sa.String(length=100), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.add_column("videos", sa.Column("user_id", sa.Uuid(), nullable=True))
    op.create_foreign_key(
        "fk_videos_user_id_users",
        "videos",
        "users",
        ["user_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_videos_user_id", "videos", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_videos_user_id", table_name="videos")
    op.drop_constraint("fk_videos_user_id_users", "videos", type_="foreignkey")
    op.drop_column("videos", "user_id")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
