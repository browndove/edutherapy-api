"""Appointments, conversations and messages. These classes match the database exactly."""

import enum
from datetime import datetime

from sqlalchemy import Enum, Index, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.types import EMPTY, NOW, Timestamp, fk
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
    __table_args__ = (
        Index("Appointment_counsellorId_startsAt_idx", "counsellorId", "startsAt"),
        Index("Appointment_studentId_startsAt_idx", "studentId", "startsAt"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    student_id: Mapped[str] = mapped_column("studentId", Text, fk("User.id", "Appointment_studentId_fkey"))
    counsellor_id: Mapped[str] = mapped_column(
        "counsellorId", Text, fk("User.id", "Appointment_counsellorId_fkey")
    )
    starts_at: Mapped[datetime] = mapped_column("startsAt", Timestamp)
    ends_at: Mapped[datetime] = mapped_column("endsAt", Timestamp)
    session_type: Mapped[SessionType] = mapped_column(
        "sessionType", Enum(SessionType, name="SessionType", create_type=False)
    )
    status: Mapped[AppointmentStatus] = mapped_column(
        Enum(AppointmentStatus, name="AppointmentStatus", create_type=False),
        server_default=text("'SCHEDULED'::\"AppointmentStatus\""),
    )
    reason: Mapped[str] = mapped_column(Text, server_default=EMPTY)
    meeting_link: Mapped[str | None] = mapped_column("meetingLink", Text)
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, server_default=NOW)
    cancelled_at: Mapped[datetime | None] = mapped_column("cancelledAt", Timestamp)


class Conversation(Base):
    __tablename__ = "Conversation"
    __table_args__ = (
        Index("Conversation_studentId_counsellorId_key", "studentId", "counsellorId", unique=True),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    student_id: Mapped[str] = mapped_column("studentId", Text, fk("User.id", "Conversation_studentId_fkey"))
    counsellor_id: Mapped[str] = mapped_column(
        "counsellorId", Text, fk("User.id", "Conversation_counsellorId_fkey")
    )
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column("updatedAt", Timestamp)

    student: Mapped[User] = relationship(foreign_keys=[student_id])
    counsellor: Mapped[User] = relationship(foreign_keys=[counsellor_id])

    def includes(self, user_id: str) -> bool:
        return user_id in (self.student_id, self.counsellor_id)

    def other_party(self, user_id: str) -> User:
        return self.counsellor if user_id == self.student_id else self.student


class Message(Base):
    __tablename__ = "Message"
    __table_args__ = (Index("Message_conversationId_createdAt_idx", "conversationId", "createdAt"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    conversation_id: Mapped[str] = mapped_column(
        "conversationId", Text, fk("Conversation.id", "Message_conversationId_fkey")
    )
    sender_id: Mapped[str] = mapped_column("senderId", Text, fk("User.id", "Message_senderId_fkey"))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, server_default=NOW)
    read_at: Mapped[datetime | None] = mapped_column("readAt", Timestamp)
