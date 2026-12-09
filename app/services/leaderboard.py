"""The opt-in leaderboard: monthly points for wellbeing habits.

Points come only from self-care activity (check-ins, self-checks, reminders done, community posts,
saved resources). Counselling sessions, messages and Ama chats never earn points, so the ranking
can't reveal who is getting support. Only students who join appear, under a nickname.
"""

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta

import sqlalchemy as sa
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.time import utcnow
from app.models import LeaderboardProfile, Reminder, User, UserPhoto
from app.schemas.leaderboard import (
    Board,
    BoardEntry,
    JoinIn,
    MyStanding,
    PointRule,
)


@dataclass(frozen=True)
class Source:
    key: str
    label: str
    points: int
    daily_cap: int
    table: sa.TableClause
    user_col: str
    time_col: str
    day_string: bool = False  # MoodEntry stores the day as "YYYY-MM-DD"
    where: tuple = ()


def _t(name: str, *cols: str) -> sa.TableClause:
    # Lightweight table handles: these tables are still managed by the website, so they have no model here.
    return sa.table(name, *(sa.column(c) for c in cols))


MOOD = _t("MoodEntry", "userId", "day")
SCREENING = _t("ScreeningResult", "userId", "createdAt")
THREAD = _t("Thread", "authorId", "createdAt")
REPLY = _t("Reply", "authorId", "createdAt")
FAVOURITE = _t("Favourite", "userId", "createdAt")
REMINDER = Reminder.__table__

SOURCES = [
    Source("checkin", "Daily mood check-in", 10, 1, MOOD, "userId", "day", day_string=True),
    Source("selfcheck", "Self-check completed", 15, 1, SCREENING, "userId", "createdAt"),
    Source(
        "reminder",
        "Reminder ticked off",
        5,
        3,
        REMINDER,
        "userId",
        "doneAt",
        where=(REMINDER.c.done.is_(True),),
    ),
    Source("post", "Community post", 5, 1, THREAD, "authorId", "createdAt"),
    Source("reply", "Community reply", 3, 2, REPLY, "authorId", "createdAt"),
    Source("saved", "Resource saved", 2, 3, FAVOURITE, "userId", "createdAt"),
]

NICKNAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _.-]{1,18}[A-Za-z0-9]$")


def rules() -> list[PointRule]:
    return [PointRule(label=s.label, points=s.points, daily_cap=s.daily_cap) for s in SOURCES]


def _daily_counts(db: Session, src: Source, start: date, user_ids: list[str]) -> list[tuple[str, date, int]]:
    user = src.table.c[src.user_col]
    when = src.table.c[src.time_col]
    if src.day_string:
        day = when
        cond = when >= start.isoformat()
    else:
        day = func.date(when)
        cond = when >= datetime.combine(start, datetime.min.time())
    rows = db.execute(
        select(user, day, func.count())
        .select_from(src.table)
        .where(user.in_(user_ids), cond, *src.where)
        .group_by(user, day)
    ).all()
    out = []
    for uid, d, n in rows:
        out.append((uid, date.fromisoformat(d) if isinstance(d, str) else d, n))
    return out


def points_by_user(db: Session, user_ids: list[str], today: date) -> dict[str, dict[str, int]]:
    """{user: {"month": .., "week": .., "today": ..}} for the current calendar month (Accra = UTC)."""
    month_start = today.replace(day=1)
    week_start = max(month_start, today - timedelta(days=today.weekday()))
    totals: dict[str, dict[str, int]] = defaultdict(lambda: {"month": 0, "week": 0, "today": 0})
    if not user_ids:
        return totals
    for src in SOURCES:
        for uid, d, n in _daily_counts(db, src, month_start, user_ids):
            if d is None or d < month_start or d > today:
                continue
            pts = min(n, src.daily_cap) * src.points
            t = totals[uid]
            t["month"] += pts
            if d >= week_start:
                t["week"] += pts
            if d == today:
                t["today"] += pts
    return totals


def board(db: Session, me: User) -> Board:
    now = utcnow()
    today = now.date()
    members = db.scalars(select(LeaderboardProfile)).all()
    ids = [m.user_id for m in members]
    totals = points_by_user(db, list({*ids, me.id}), today)
    with_photo = set(db.scalars(select(UserPhoto.user_id).where(UserPhoto.user_id.in_(ids))))

    ranked = sorted(members, key=lambda m: (-totals[m.user_id]["month"], m.joined_at))
    entries = [
        BoardEntry(
            rank=i + 1,
            nickname=m.nickname,
            points=totals[m.user_id]["month"],
            photo_id=m.user_id if m.show_photo and m.user_id in with_photo else None,
            avatar_seed=m.user_id,
            is_me=m.user_id == me.id,
        )
        for i, m in enumerate(ranked)
    ]
    mine = next((m for m in members if m.user_id == me.id), None)
    my_rank = next((e.rank for e in entries if e.is_me), None)
    t = totals[me.id]
    return Board(
        period=now.strftime("%B %Y"),
        month_name=now.strftime("%B"),
        joined=mine is not None,
        me=MyStanding(
            nickname=mine.nickname if mine else None,
            show_photo=mine.show_photo if mine else True,
            rank=my_rank,
            of=len(entries),
            points=t["month"],
            week=t["week"],
            today=t["today"],
        ),
        entries=entries,
        rules=rules(),
    )


def _clean_nickname(db: Session, me: User, raw: str) -> str:
    nickname = " ".join(raw.split())
    if not NICKNAME.match(nickname):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Nicknames are 3 to 20 letters or numbers (spaces, dots, dashes and underscores allowed inside).",
        )
    taken = db.scalar(
        select(LeaderboardProfile.user_id).where(
            func.lower(LeaderboardProfile.nickname) == nickname.lower(), LeaderboardProfile.user_id != me.id
        )
    )
    if taken:
        raise HTTPException(status.HTTP_409_CONFLICT, "That nickname is taken. Try another.")
    if nickname.lower() == me.full_name.strip().lower():
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT, "Pick a nickname that isn't your real name."
        )
    return nickname


def join(db: Session, me: User, data: JoinIn) -> None:
    """Join, or change your nickname / photo setting."""
    nickname = _clean_nickname(db, me, data.nickname)
    now = utcnow()
    profile = db.get(LeaderboardProfile, me.id)
    if profile is None:
        profile = LeaderboardProfile(user_id=me.id, joined_at=now)
        db.add(profile)
    profile.nickname = nickname
    profile.show_photo = data.show_photo
    profile.updated_at = now
    db.commit()


def leave(db: Session, me: User) -> None:
    profile = db.get(LeaderboardProfile, me.id)
    if profile is not None:
        db.delete(profile)
        db.commit()
