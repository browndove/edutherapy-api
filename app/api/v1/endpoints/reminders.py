"""Reminders: your own, and ones a counsellor shares with their student."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.api.deps import DbSession, require_roles
from app.core.realtime import hub
from app.models import Role, User
from app.schemas.messaging import PersonOut
from app.schemas.reminder import ReminderIn, ReminderOut, ReminderUpdate
from app.services import reminders

router = APIRouter(prefix="/reminders", tags=["reminders"])
Member = Annotated[User, Depends(require_roles(Role.STUDENT, Role.COUNSELLOR))]
Counsellor = Annotated[User, Depends(require_roles(Role.COUNSELLOR))]
ALIASES = {"response_model_by_alias": True}


async def _announce(r, me: User, action: str) -> None:
    """Tell both sides' open pages. The student also gets an alert when a counsellor shares one."""
    event = {"type": "reminder", "action": action, "reminderId": r.id, "from": me.id}
    if r.shared:
        event["senderName"] = me.full_name
        event["title"] = r.title
    await hub.send_to_users(reminders.participants(r), event)


@router.get("", response_model=list[ReminderOut], **ALIASES)
def list_reminders(db: DbSession, me: Member):
    """Your reminders and the ones you've shared with students, soonest first."""
    return reminders.list_for(db, me)


@router.get("/students", response_model=list[PersonOut], **ALIASES)
def shareable_students(db: DbSession, me: Counsellor):
    """Students you can share a reminder with (they booked with you or messaged you)."""
    return [reminders.person(s) for s in reminders.my_students(db, me)]


@router.post("", response_model=ReminderOut, status_code=status.HTTP_201_CREATED, **ALIASES)
async def create_reminder(payload: ReminderIn, db: DbSession, me: Member):
    """Add a reminder. Counsellors can set studentId to share it with their student."""
    r = reminders.create(db, me, payload)
    await _announce(r, me, "created")
    return reminders.to_out(r, me)


@router.patch("/{reminder_id}", response_model=ReminderOut, **ALIASES)
async def update_reminder(reminder_id: str, payload: ReminderUpdate, db: DbSession, me: Member):
    """Mark done / not done (the person it's for), or edit the title, note or time (its author)."""
    r = reminders.update(db, me, reminder_id, payload)
    await _announce(r, me, "updated")
    return reminders.to_out(r, me)


@router.delete("/{reminder_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_reminder(reminder_id: str, db: DbSession, me: Member):
    """Delete a reminder you added."""
    notify = reminders.delete(db, me, reminder_id)
    await hub.send_to_users(
        notify, {"type": "reminder", "action": "deleted", "reminderId": reminder_id, "from": me.id}
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
