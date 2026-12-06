"""Time helpers. Prisma stores timestamps as UTC without a time zone."""

from datetime import UTC, datetime
from typing import Annotated

from pydantic import PlainSerializer


def utcnow() -> datetime:
    """Now, as a naive UTC datetime (the format the database holds)."""
    return datetime.now(UTC).replace(tzinfo=None)


def _iso_utc(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


# Use in schemas: always sent as ISO 8601 with a trailing Z, e.g. "2026-12-06T10:24:00Z".
UtcDatetime = Annotated[datetime, PlainSerializer(_iso_utc, return_type=str)]
