"""The opt-in leaderboard (students only)."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import DbSession, require_roles
from app.models import Role, User
from app.schemas.leaderboard import Board, JoinIn
from app.services import leaderboard

router = APIRouter(prefix="/leaderboard", tags=["leaderboard"])
Student = Annotated[User, Depends(require_roles(Role.STUDENT))]
ALIASES = {"response_model_by_alias": True}


@router.get("", response_model=Board, **ALIASES)
def get_board(db: DbSession, me: Student):
    """This month's ranking of students who joined, by nickname, plus your own points."""
    return leaderboard.board(db, me)


@router.put("/me", response_model=Board, **ALIASES)
def join_board(payload: JoinIn, db: DbSession, me: Student):
    """Join the leaderboard (or change your nickname / whether your photo shows)."""
    leaderboard.join(db, me, payload)
    return leaderboard.board(db, me)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def leave_board(db: DbSession, me: Student):
    """Leave the leaderboard. Your activity is no longer ranked or shown."""
    leaderboard.leave(db, me)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
