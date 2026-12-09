"""JSON for the leaderboard."""

from pydantic import Field

from app.schemas.user import ApiModel


class PointRule(ApiModel):
    label: str
    points: int
    daily_cap: int


class BoardEntry(ApiModel):
    rank: int
    nickname: str
    points: int
    # Set only when the student chose to show their photo and has one: the id for /api/avatar/{id}.
    photo_id: str | None = None
    avatar_seed: str
    is_me: bool = False


class MyStanding(ApiModel):
    nickname: str | None = None
    show_photo: bool = True
    rank: int | None = None  # None until you join
    of: int = 0
    points: int = 0
    week: int = 0
    today: int = 0


class Board(ApiModel):
    period: str  # "December 2026"
    month_name: str  # "December"
    joined: bool
    me: MyStanding
    entries: list[BoardEntry]
    rules: list[PointRule]


class JoinIn(ApiModel):
    nickname: str = Field(min_length=1, max_length=40)
    show_photo: bool = True
