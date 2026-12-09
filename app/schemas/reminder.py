"""JSON for reminders."""

from datetime import UTC, datetime

from pydantic import Field, field_validator

from app.core.time import UtcDatetime
from app.schemas.messaging import PersonOut
from app.schemas.user import ApiModel


def _naive_utc(v: datetime) -> datetime:
    # Stored like Prisma: UTC without a time zone. Times without a zone are taken as UTC.
    return v.astimezone(UTC).replace(tzinfo=None) if v.tzinfo else v


class ReminderIn(ApiModel):
    """A new reminder. Counsellors may set student_id to share it with one of their students."""

    title: str = Field(min_length=1, max_length=120)
    note: str = Field(default="", max_length=500)
    due_at: datetime
    student_id: str | None = None

    @field_validator("title", "note")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()

    @field_validator("title")
    @classmethod
    def _title(cls, v: str) -> str:
        if not v:
            raise ValueError("Give the reminder a title.")
        return v

    @field_validator("due_at")
    @classmethod
    def _due(cls, v: datetime) -> datetime:
        return _naive_utc(v)


class ReminderUpdate(ApiModel):
    """Change a reminder. Only the person it's for can mark it done; only its author can edit it."""

    done: bool | None = None
    title: str | None = Field(default=None, min_length=1, max_length=120)
    note: str | None = Field(default=None, max_length=500)
    due_at: datetime | None = None

    @field_validator("title", "note")
    @classmethod
    def _strip(cls, v: str | None) -> str | None:
        return v.strip() if v is not None else None

    @field_validator("due_at")
    @classmethod
    def _due(cls, v: datetime | None) -> datetime | None:
        return _naive_utc(v) if v is not None else None


class ReminderOut(ApiModel):
    id: str
    title: str
    note: str = ""
    due_at: UtcDatetime
    done: bool = False
    done_at: UtcDatetime | None = None
    shared: bool = False
    # Who it's for and who wrote it. mine: it's on my own list; can_edit: I wrote it.
    user: PersonOut
    created_by: PersonOut
    mine: bool = True
    can_edit: bool = True
    created_at: UtcDatetime
