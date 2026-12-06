"""Baseline: every table, enum, key and index as the website created them.

Revision ID: 0001
Revises:
Create Date: 2026-12-06

On a NEW, empty database: `alembic upgrade head` creates everything.
On the EXISTING database (already has these tables): `alembic stamp 0001` once, so Alembic knows
it is up to date without creating anything.
"""

from collections.abc import Sequence
from pathlib import Path

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SQL = Path(__file__).resolve().parent.parent / "sql" / "0001_baseline.sql"


def _statements() -> list[str]:
    text = "\n".join(line for line in SQL.read_text().splitlines() if not line.startswith("--"))
    return [s.strip() for s in text.split(";\n") if s.strip()]


def upgrade() -> None:
    for statement in _statements():
        op.execute(statement.rstrip(";"))


def downgrade() -> None:
    raise RuntimeError(
        "The baseline can't be undone. Drop the database instead if you really mean to start over."
    )
