"""Student-to-student chats: requests that need approval, messages and blocks.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-06 12:32:36.117818
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


PEER_STATUS = postgresql.ENUM("PENDING", "ACCEPTED", "DECLINED", name="PeerStatus", create_type=False)


def upgrade() -> None:
    PEER_STATUS.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "Block",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("blockerId", sa.Text(), nullable=False),
        sa.Column("blockedId", sa.Text(), nullable=False),
        sa.Column(
            "createdAt",
            postgresql.TIMESTAMP(precision=3),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["blockedId"], ["User.id"], name="Block_blockedId_fkey", onupdate="CASCADE", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["blockerId"], ["User.id"], name="Block_blockerId_fkey", onupdate="CASCADE", ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("Block_blockedId_idx", "Block", ["blockedId"], unique=False)
    op.create_index("Block_blockerId_blockedId_key", "Block", ["blockerId", "blockedId"], unique=True)
    op.create_table(
        "PeerConversation",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("userAId", sa.Text(), nullable=False),
        sa.Column("userBId", sa.Text(), nullable=False),
        sa.Column("requestedById", sa.Text(), nullable=False),
        sa.Column("status", PEER_STATUS, server_default=sa.text("'PENDING'::\"PeerStatus\""), nullable=False),
        sa.Column("note", sa.Text(), server_default=sa.text("''::text"), nullable=False),
        sa.Column(
            "createdAt",
            postgresql.TIMESTAMP(precision=3),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("updatedAt", postgresql.TIMESTAMP(precision=3), nullable=False),
        sa.Column("acceptedAt", postgresql.TIMESTAMP(precision=3), nullable=True),
        sa.ForeignKeyConstraint(
            ["requestedById"],
            ["User.id"],
            name="PeerConversation_requestedById_fkey",
            onupdate="CASCADE",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["userAId"],
            ["User.id"],
            name="PeerConversation_userAId_fkey",
            onupdate="CASCADE",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["userBId"],
            ["User.id"],
            name="PeerConversation_userBId_fkey",
            onupdate="CASCADE",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "PeerConversation_userAId_userBId_key", "PeerConversation", ["userAId", "userBId"], unique=True
    )
    op.create_index("PeerConversation_userBId_idx", "PeerConversation", ["userBId"], unique=False)
    op.create_table(
        "PeerMessage",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("conversationId", sa.Text(), nullable=False),
        sa.Column("senderId", sa.Text(), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "createdAt",
            postgresql.TIMESTAMP(precision=3),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("readAt", postgresql.TIMESTAMP(precision=3), nullable=True),
        sa.ForeignKeyConstraint(
            ["conversationId"],
            ["PeerConversation.id"],
            name="PeerMessage_conversationId_fkey",
            onupdate="CASCADE",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["senderId"],
            ["User.id"],
            name="PeerMessage_senderId_fkey",
            onupdate="CASCADE",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "PeerMessage_conversationId_createdAt_idx",
        "PeerMessage",
        ["conversationId", "createdAt"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("PeerMessage_conversationId_createdAt_idx", table_name="PeerMessage")
    op.drop_table("PeerMessage")
    op.drop_index("PeerConversation_userBId_idx", table_name="PeerConversation")
    op.drop_index("PeerConversation_userAId_userBId_key", table_name="PeerConversation")
    op.drop_table("PeerConversation")
    op.drop_index("Block_blockerId_blockedId_key", table_name="Block")
    op.drop_index("Block_blockedId_idx", table_name="Block")
    op.drop_table("Block")
    PEER_STATUS.drop(op.get_bind(), checkfirst=True)
