"""Profile photos and the opt-in leaderboard.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-09 11:40:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NOW = sa.text("CURRENT_TIMESTAMP")


def upgrade() -> None:
    op.create_table(
        "UserPhoto",
        sa.Column("userId", sa.Text(), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column("contentType", sa.Text(), nullable=False),
        sa.Column("updatedAt", postgresql.TIMESTAMP(precision=3), server_default=NOW, nullable=False),
        sa.ForeignKeyConstraint(
            ["userId"], ["User.id"], name="UserPhoto_userId_fkey", onupdate="CASCADE", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("userId"),
    )
    op.create_table(
        "LeaderboardProfile",
        sa.Column("userId", sa.Text(), nullable=False),
        sa.Column("nickname", sa.Text(), nullable=False),
        sa.Column("showPhoto", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("joinedAt", postgresql.TIMESTAMP(precision=3), server_default=NOW, nullable=False),
        sa.Column("updatedAt", postgresql.TIMESTAMP(precision=3), nullable=False),
        sa.ForeignKeyConstraint(
            ["userId"],
            ["User.id"],
            name="LeaderboardProfile_userId_fkey",
            onupdate="CASCADE",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("userId"),
    )
    op.create_index(
        "LeaderboardProfile_nickname_key",
        "LeaderboardProfile",
        [sa.literal_column('lower("nickname")')],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("LeaderboardProfile_nickname_key", table_name="LeaderboardProfile")
    op.drop_table("LeaderboardProfile")
    op.drop_table("UserPhoto")
