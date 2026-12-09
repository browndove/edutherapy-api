"""Reminders: a student's or counsellor's own, or one a counsellor shares with their student."""

from datetime import datetime

from sqlalchemy import Boolean, Index, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.types import EMPTY, NOW, Timestamp, fk
from app.models.user import User


class Reminder(Base):
    """user_id is who the reminder is for; created_by_id is who wrote it (the same person unless
    a counsellor shared it with a student)."""

    __tablename__ = "Reminder"
    __table_args__ = (
        Index("Reminder_userId_dueAt_idx", "userId", "dueAt"),
        Index("Reminder_createdById_idx", "createdById"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    user_id: Mapped[str] = mapped_column("userId", Text, fk("User.id", "Reminder_userId_fkey"))
    created_by_id: Mapped[str] = mapped_column(
        "createdById", Text, fk("User.id", "Reminder_createdById_fkey")
    )
    title: Mapped[str] = mapped_column(Text)
    note: Mapped[str] = mapped_column(Text, server_default=EMPTY)
    due_at: Mapped[datetime] = mapped_column("dueAt", Timestamp)
    done: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    done_at: Mapped[datetime | None] = mapped_column("doneAt", Timestamp)
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column("updatedAt", Timestamp)

    user: Mapped[User] = relationship(foreign_keys=[user_id])
    created_by: Mapped[User] = relationship(foreign_keys=[created_by_id])

    @property
    def shared(self) -> bool:
        return self.user_id != self.created_by_id
