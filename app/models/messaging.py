"""Conversations, messages and the appointment fields messaging needs (mirrors prisma/schema.prisma)."""

import enum
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.user import User


class SessionType(enum.StrEnum):
    IN_PERSON = "IN_PERSON"
    VIDEO = "VIDEO"
    PHONE = "PHONE"


class AppointmentStatus(enum.StrEnum):
    SCHEDULED = "SCHEDULED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    NO_SHOW = "NO_SHOW"


class Appointment(Base):
    __tablename__ = "Appointment"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    student_id: Mapped[str] = mapped_column("studentId", ForeignKey("User.id"))
    counsellor_id: Mapped[str] = mapped_column("counsellorId", ForeignKey("User.id"))
    starts_at: Mapped[datetime] = mapped_column("startsAt", DateTime)
    ends_at: Mapped[datetime] = mapped_column("endsAt", DateTime)
    session_type: Mapped[SessionType] = mapped_column(
        "sessionType", Enum(SessionType, name="SessionType", create_type=False)
    )
    status: Mapped[AppointmentStatus] = mapped_column(
        Enum(AppointmentStatus, name="AppointmentStatus", create_type=False)
    )
    meeting_link: Mapped[str | None] = mapped_column("meetingLink", String)


class Conversation(Base):
    __tablename__ = "Conversation"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    student_id: Mapped[str] = mapped_column("studentId", ForeignKey("User.id"))
    counsellor_id: Mapped[str] = mapped_column("counsellorId", ForeignKey("User.id"))
    created_at: Mapped[datetime] = mapped_column("createdAt", DateTime)
    updated_at: Mapped[datetime] = mapped_column("updatedAt", DateTime)

    student: Mapped[User] = relationship(foreign_keys=[student_id])
    counsellor: Mapped[User] = relationship(foreign_keys=[counsellor_id])

    def includes(self, user_id: str) -> bool:
        return user_id in (self.student_id, self.counsellor_id)

    def other_party(self, user_id: str) -> User:
        return self.counsellor if user_id == self.student_id else self.student


class Message(Base):
    __tablename__ = "Message"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    conversation_id: Mapped[str] = mapped_column("conversationId", ForeignKey("Conversation.id"))
    sender_id: Mapped[str] = mapped_column("senderId", ForeignKey("User.id"))
    body: Mapped[str] = mapped_column(String)
    created_at: Mapped[datetime] = mapped_column("createdAt", DateTime)
    read_at: Mapped[datetime | None] = mapped_column("readAt", DateTime)
