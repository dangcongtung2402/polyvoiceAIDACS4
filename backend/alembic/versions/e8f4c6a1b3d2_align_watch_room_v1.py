"""align watch room v1 lifecycle fields

Revision ID: e8f4c6a1b3d2
Revises: d4e9b2a7c1f6
Create Date: 2026-10-04
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e8f4c6a1b3d2"
down_revision: Union[str, Sequence[str], None] = "d4e9b2a7c1f6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "watch_rooms",
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "room_members",
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.execute(
        sa.text(
            "UPDATE watch_rooms SET status = CASE "
            "WHEN lower(status) = 'active' THEN 'ACTIVE' "
            "WHEN lower(status) = 'ended' THEN 'ENDED' ELSE status END"
        )
    )
    with op.batch_alter_table("watch_rooms") as batch_op:
        batch_op.alter_column(
            "status",
            existing_type=sa.String(length=32),
            nullable=False,
            server_default=sa.text("'ACTIVE'"),
        )
        batch_op.create_check_constraint(
            "ck_watch_rooms_status", "status IN ('ACTIVE', 'ENDED')"
        )


def downgrade() -> None:
    with op.batch_alter_table("watch_rooms") as batch_op:
        batch_op.drop_constraint("ck_watch_rooms_status", type_="check")
        batch_op.alter_column(
            "status",
            existing_type=sa.String(length=32),
            nullable=False,
            server_default=sa.text("'active'"),
        )
    op.execute(sa.text("UPDATE watch_rooms SET status = lower(status)"))
    op.drop_column("room_members", "last_seen_at")
    op.drop_column("watch_rooms", "ended_at")
