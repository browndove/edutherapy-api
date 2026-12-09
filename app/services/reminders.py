"""Reminders.

Rules:
- Students and counsellors keep their own reminders.
- A counsellor can share a reminder with a student who has booked with them or messaged them.
  The student sees it with "Added by"; the counsellor sees it on their list as "Shared with".
- Only the person a reminder is for can mark it done. Only its author can edit or delete it.
"""

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.ids import new_id
from app.core.time import utcnow
from app.models import Appointment, Conversation, Reminder, Role, User
from app.schemas.messaging import PersonOut
from app.schemas.reminder import ReminderIn, ReminderOut, ReminderUpdate

LIST_LIMIT = 500


def person(user: User) -> PersonOut:
    subtitle = "Counsellor" if user.role == Role.COUNSELLOR else "Student"
    return PersonOut(id=user.id, full_name=user.full_name, role=user.role, subtitle=subtitle)


def to_out(r: Reminder, me: User) -> ReminderOut:
    return ReminderOut(
        id=r.id,
        title=r.title,
        note=r.note,
        due_at=r.due_at,
        done=r.done,
        done_at=r.done_at,
        shared=r.shared,
        user=person(r.user),
        created_by=person(r.created_by),
        mine=r.user_id == me.id,
        can_edit=r.created_by_id == me.id,
        created_at=r.created_at,
    )


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Reminder not found.")


def my_students(db: Session, counsellor: User) -> list[User]:
    """Students a counsellor may share reminders with: booked with them or messaged them."""
    booked = select(Appointment.student_id).where(Appointment.counsellor_id == counsellor.id)
    messaged = select(Conversation.student_id).where(Conversation.counsellor_id == counsellor.id)
    return list(
        db.scalars(
            select(User)
            .where(
                User.role == Role.STUDENT,
                User.is_active.is_(True),
                or_(User.id.in_(booked), User.id.in_(messaged)),
            )
            .order_by(User.full_name)
        )
    )


def list_for(db: Session, me: User) -> list[ReminderOut]:
    """My reminders, plus ones I've shared with students. Soonest first."""
    rows = db.scalars(
        select(Reminder)
        .options(joinedload(Reminder.user), joinedload(Reminder.created_by))
        .where(or_(Reminder.user_id == me.id, Reminder.created_by_id == me.id))
        .order_by(Reminder.due_at)
        .limit(LIST_LIMIT)
    ).all()
    return [to_out(r, me) for r in rows]


def create(db: Session, me: User, data: ReminderIn) -> Reminder:
    owner_id = me.id
    if data.student_id and data.student_id != me.id:
        if me.role != Role.COUNSELLOR:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Only counsellors can share reminders.")
        if data.student_id not in {s.id for s in my_students(db, me)}:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "You can only share reminders with your own students."
            )
        owner_id = data.student_id
    now = utcnow()
    r = Reminder(
        id=new_id(),
        user_id=owner_id,
        created_by_id=me.id,
        title=data.title,
        note=data.note,
        due_at=data.due_at,
        done=False,
        created_at=now,
        updated_at=now,
    )
    db.add(r)
    db.commit()
    return _load(db, r.id)


def _load(db: Session, reminder_id: str) -> Reminder:
    r = db.scalar(
        select(Reminder)
        .options(joinedload(Reminder.user), joinedload(Reminder.created_by))
        .where(Reminder.id == reminder_id)
    )
    if r is None:
        raise _not_found()
    return r


def _visible(db: Session, me: User, reminder_id: str) -> Reminder:
    r = _load(db, reminder_id)
    if me.id not in (r.user_id, r.created_by_id):
        raise _not_found()
    return r


def update(db: Session, me: User, reminder_id: str, data: ReminderUpdate) -> Reminder:
    r = _visible(db, me, reminder_id)
    if data.done is not None:
        if r.user_id != me.id:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Only the student can mark this reminder done.")
        r.done = data.done
        r.done_at = utcnow() if data.done else None
    edits = {
        k: v
        for k, v in (("title", data.title), ("note", data.note), ("due_at", data.due_at))
        if v is not None
    }
    if edits:
        if r.created_by_id != me.id:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "Only the person who added this reminder can edit it."
            )
        if "title" in edits and not edits["title"]:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Give the reminder a title.")
        for k, v in edits.items():
            setattr(r, k, v)
    r.updated_at = utcnow()
    db.commit()
    return _load(db, r.id)


def delete(db: Session, me: User, reminder_id: str) -> list[str]:
    """Deletes a reminder you added. Returns who should hear about it."""
    r = _visible(db, me, reminder_id)
    if r.created_by_id != me.id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Only the person who added this reminder can delete it."
        )
    notify = participants(r)
    db.delete(r)
    db.commit()
    return notify


def participants(r: Reminder) -> list[str]:
    return list({r.user_id, r.created_by_id})
