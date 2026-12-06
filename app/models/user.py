"""Table models that mirror the existing Prisma schema (prisma/schema.prisma).

Prisma owns the table structure for now: change tables in schema.prisma, run `npm run db:push`,
then update these classes to match. Table and column names keep Prisma's spelling ("User", "fullName").
"""

import enum
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db import Base


class Role(enum.StrEnum):
    STUDENT = "STUDENT"
    COUNSELLOR = "COUNSELLOR"
    ADMIN = "ADMIN"


class User(Base):
    __tablename__ = "User"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    email: Mapped[str] = mapped_column(String, unique=True)
    password_hash: Mapped[str] = mapped_column("passwordHash", String)
    full_name: Mapped[str] = mapped_column("fullName", String)
    role: Mapped[Role] = mapped_column(Enum(Role, name="Role", create_type=False))
    student_number: Mapped[str | None] = mapped_column("studentNumber", String)
    is_active: Mapped[bool] = mapped_column("isActive", Boolean)
    must_change_password: Mapped[bool] = mapped_column("mustChangePassword", Boolean)
    password_changed_at: Mapped[datetime | None] = mapped_column("passwordChangedAt", DateTime)
    imported_at: Mapped[datetime | None] = mapped_column("importedAt", DateTime)
    created_at: Mapped[datetime] = mapped_column("createdAt", DateTime)
    updated_at: Mapped[datetime] = mapped_column("updatedAt", DateTime)

    counsellor_profile: Mapped["CounsellorProfile | None"] = relationship(
        back_populates="user", uselist=False
    )


class CounsellorProfile(Base):
    __tablename__ = "CounsellorProfile"

    user_id: Mapped[str] = mapped_column("userId", ForeignKey("User.id"), primary_key=True)
    specialization: Mapped[str] = mapped_column(String)
    bio: Mapped[str] = mapped_column(String)
    years_experience: Mapped[int] = mapped_column("yearsExperience", Integer)
    office_location: Mapped[str] = mapped_column("officeLocation", String)
    offers_in_person: Mapped[bool] = mapped_column("offersInPerson", Boolean)
    offers_video: Mapped[bool] = mapped_column("offersVideo", Boolean)
    offers_phone: Mapped[bool] = mapped_column("offersPhone", Boolean)

    user: Mapped[User] = relationship(back_populates="counsellor_profile")
