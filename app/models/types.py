"""Column helpers that match the database exactly (text ids, timestamp(3), Prisma-style keys)."""

from sqlalchemy import ForeignKey, text
from sqlalchemy.dialects.postgresql import TIMESTAMP

# Prisma's DateTime: timestamp(3) without time zone, holding UTC.
Timestamp = TIMESTAMP(precision=3)
NOW = text("CURRENT_TIMESTAMP")
EMPTY = text("''::text")


def fk(target: str, name: str) -> ForeignKey:
    """Foreign key named and behaving like Prisma's: cascades on update and delete."""
    return ForeignKey(target, name=name, onupdate="CASCADE", ondelete="CASCADE")
