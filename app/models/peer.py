"""Student-to-student chats: requests that need the other student's approval, messages and blocks."""

import enum
from datetime import datetime

from sqlalchemy import Enum, Index, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.types import EMPTY, NOW, Timestamp, fk
from app.models.user import User


class PeerStatus(enum.StrEnum):
    PENDING = "PENDING"  # requested, waiting for the other student
    ACCEPTED = "ACCEPTED"  # both agreed: messages can flow
    DECLINED = "DECLINED"  # the other student said no (the requester is never told)


class PeerConversation(Base):
    """One per pair of students. userA/userB are stored in id order so a pair can only exist once."""

    __tablename__ = "PeerConversation"
    __table_args__ = (
        Index("PeerConversation_userAId_userBId_key", "userAId", "userBId", unique=True),
        Index("PeerConversation_userBId_idx", "userBId"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    user_a_id: Mapped[str] = mapped_column("userAId", Text, fk("User.id", "PeerConversation_userAId_fkey"))
    user_b_id: Mapped[str] = mapped_column("userBId", Text, fk("User.id", "PeerConversation_userBId_fkey"))
    requested_by_id: Mapped[str] = mapped_column(
        "requestedById", Text, fk("User.id", "PeerConversation_requestedById_fkey")
    )
    status: Mapped[PeerStatus] = mapped_column(
        Enum(PeerStatus, name="PeerStatus", create_type=False),
        server_default=text("'PENDING'::\"PeerStatus\""),
    )
    note: Mapped[str] = mapped_column(Text, server_default=EMPTY)
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column("updatedAt", Timestamp)
    accepted_at: Mapped[datetime | None] = mapped_column("acceptedAt", Timestamp)

    user_a: Mapped[User] = relationship(foreign_keys=[user_a_id])
    user_b: Mapped[User] = relationship(foreign_keys=[user_b_id])

    def includes(self, user_id: str) -> bool:
        return user_id in (self.user_a_id, self.user_b_id)

    def other_id(self, user_id: str) -> str:
        return self.user_b_id if user_id == self.user_a_id else self.user_a_id

    def other_party(self, user_id: str) -> User:
        return self.user_b if user_id == self.user_a_id else self.user_a


class PeerMessage(Base):
    __tablename__ = "PeerMessage"
    __table_args__ = (Index("PeerMessage_conversationId_createdAt_idx", "conversationId", "createdAt"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    conversation_id: Mapped[str] = mapped_column(
        "conversationId", Text, fk("PeerConversation.id", "PeerMessage_conversationId_fkey")
    )
    sender_id: Mapped[str] = mapped_column("senderId", Text, fk("User.id", "PeerMessage_senderId_fkey"))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, server_default=NOW)
    read_at: Mapped[datetime | None] = mapped_column("readAt", Timestamp)


class Block(Base):
    """blocker no longer receives anything from blocked (requests or messages)."""

    __tablename__ = "Block"
    __table_args__ = (
        Index("Block_blockerId_blockedId_key", "blockerId", "blockedId", unique=True),
        Index("Block_blockedId_idx", "blockedId"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    blocker_id: Mapped[str] = mapped_column("blockerId", Text, fk("User.id", "Block_blockerId_fkey"))
    blocked_id: Mapped[str] = mapped_column("blockedId", Text, fk("User.id", "Block_blockedId_fkey"))
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, server_default=NOW)
