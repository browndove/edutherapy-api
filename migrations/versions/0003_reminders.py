"""Reminders (own, or shared by a counsellor with their student).

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-09 11:10:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "Reminder",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("userId", sa.Text(), nullable=False),
        sa.Column("createdById", sa.Text(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("note", sa.Text(), server_default=sa.text("''::text"), nullable=False),
        sa.Column("dueAt", postgresql.TIMESTAMP(precision=3), nullable=False),
        sa.Column("done", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("doneAt", postgresql.TIMESTAMP(precision=3), nullable=True),
        sa.Column(
            "createdAt",
            postgresql.TIMESTAMP(precision=3),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("updatedAt", postgresql.TIMESTAMP(precision=3), nullable=False),
        sa.ForeignKeyConstraint(
            ["createdById"],
            ["User.id"],
            name="Reminder_createdById_fkey",
            onupdate="CASCADE",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["userId"], ["User.id"], name="Reminder_userId_fkey", onupdate="CASCADE", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("Reminder_createdById_idx", "Reminder", ["createdById"], unique=False)
    op.create_index("Reminder_userId_dueAt_idx", "Reminder", ["userId", "dueAt"], unique=False)


def downgrade() -> None:
    op.drop_index("Reminder_userId_dueAt_idx", table_name="Reminder")
    op.drop_index("Reminder_createdById_idx", table_name="Reminder")
    op.drop_table("Reminder")
