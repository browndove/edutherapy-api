"""Users and counsellor profiles. These classes match the database exactly; change both together
through an Alembic migration (see README)."""

import enum
from datetime import datetime

from sqlalchemy import Boolean, Enum, Index, Integer, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base
from app.models.types import EMPTY, NOW, Timestamp, fk


class Role(enum.StrEnum):
    STUDENT = "STUDENT"
    COUNSELLOR = "COUNSELLOR"
    ADMIN = "ADMIN"


class User(Base):
    __tablename__ = "User"
    __table_args__ = (
        Index("User_email_key", "email", unique=True),
        Index("User_studentNumber_idx", "studentNumber"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    email: Mapped[str] = mapped_column(Text)
    password_hash: Mapped[str] = mapped_column("passwordHash", Text)
    full_name: Mapped[str] = mapped_column("fullName", Text)
    role: Mapped[Role] = mapped_column(
        Enum(Role, name="Role", create_type=False), server_default=text("'STUDENT'::\"Role\"")
    )
    student_number: Mapped[str | None] = mapped_column("studentNumber", Text)
    is_active: Mapped[bool] = mapped_column("isActive", Boolean, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column("createdAt", Timestamp, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column("updatedAt", Timestamp)
    imported_at: Mapped[datetime | None] = mapped_column("importedAt", Timestamp)
    must_change_password: Mapped[bool] = mapped_column(
        "mustChangePassword", Boolean, server_default=text("false")
    )
    password_changed_at: Mapped[datetime | None] = mapped_column("passwordChangedAt", Timestamp)

    counsellor_profile: Mapped["CounsellorProfile | None"] = relationship(
        back_populates="user", uselist=False
    )


class CounsellorProfile(Base):
    __tablename__ = "CounsellorProfile"

    user_id: Mapped[str] = mapped_column(
        "userId", Text, fk("User.id", "CounsellorProfile_userId_fkey"), primary_key=True
    )
    specialization: Mapped[str] = mapped_column(Text, server_default=EMPTY)
    bio: Mapped[str] = mapped_column(Text, server_default=EMPTY)
    years_experience: Mapped[int] = mapped_column("yearsExperience", Integer, server_default=text("0"))
    office_location: Mapped[str] = mapped_column("officeLocation", Text, server_default=EMPTY)
    offers_in_person: Mapped[bool] = mapped_column("offersInPerson", Boolean, server_default=text("true"))
    offers_video: Mapped[bool] = mapped_column("offersVideo", Boolean, server_default=text("true"))
    offers_phone: Mapped[bool] = mapped_column("offersPhone", Boolean, server_default=text("true"))

    user: Mapped[User] = relationship(back_populates="counsellor_profile")
