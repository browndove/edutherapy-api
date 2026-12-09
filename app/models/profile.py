"""Profile photos and leaderboard membership."""

from datetime import datetime

from sqlalchemy import Boolean, Index, LargeBinary, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.types import NOW, Timestamp, fk


class UserPhoto(Base):
    """One small square photo per user (resized in the browser before upload, max 300 KB)."""

    __tablename__ = "UserPhoto"

    user_id: Mapped[str] = mapped_column(
        "userId", Text, fk("User.id", "UserPhoto_userId_fkey"), primary_key=True
    )
    data: Mapped[bytes] = mapped_column(LargeBinary)
    content_type: Mapped[str] = mapped_column("contentType", Text)
    updated_at: Mapped[datetime] = mapped_column("updatedAt", Timestamp, server_default=NOW)


class LeaderboardProfile(Base):
    """A student who chose to join the leaderboard, under a nickname. Students who never join are
    not ranked or shown anywhere."""

    __tablename__ = "LeaderboardProfile"
    __table_args__ = (Index("LeaderboardProfile_nickname_key", func.lower(text('"nickname"')), unique=True),)

    user_id: Mapped[str] = mapped_column(
        "userId", Text, fk("User.id", "LeaderboardProfile_userId_fkey"), primary_key=True
    )
    nickname: Mapped[str] = mapped_column(Text)
    show_photo: Mapped[bool] = mapped_column("showPhoto", Boolean, server_default=text("true"))
    joined_at: Mapped[datetime] = mapped_column("joinedAt", Timestamp, server_default=NOW)
    updated_at: Mapped[datetime] = mapped_column("updatedAt", Timestamp)
