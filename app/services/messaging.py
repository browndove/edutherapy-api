"""Messaging rules and database work. Same behaviour as the website's old server actions."""

import time
from collections import defaultdict, deque

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, joinedload

from app.core.ids import new_id
from app.core.time import utcnow
from app.models import Appointment, AppointmentStatus, Conversation, Message, Role, User
from app.schemas.messaging import (
    ConversationDetail,
    ConversationSummary,
    MessageOut,
    PersonOut,
    SessionOut,
)
from app.services.presence import presence_of

HISTORY_LIMIT = 300
RATE_LIMIT = 30  # messages
RATE_WINDOW = 60.0  # seconds
_sent: dict[str, deque[float]] = defaultdict(deque)


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Conversation not found.")


def _person(user: User) -> PersonOut:
    if user.role == Role.COUNSELLOR:
        spec = user.counsellor_profile.specialization if user.counsellor_profile else ""
        subtitle = f"Counsellor · {spec}" if spec else "Counsellor"
    else:
        subtitle = f"Student · {user.student_number}" if user.student_number else "Student"
    return PersonOut(id=user.id, full_name=user.full_name, role=user.role, subtitle=subtitle)


def _load(db: Session, conversation_id: str, user: User) -> Conversation:
    convo = db.scalars(
        select(Conversation)
        .where(Conversation.id == conversation_id)
        .options(
            joinedload(Conversation.student),
            joinedload(Conversation.counsellor).selectinload(User.counsellor_profile),
        )
    ).first()
    # Not a participant looks the same as not existing: don't reveal other people's conversations.
    if convo is None or not convo.includes(user.id):
        raise _not_found()
    return convo


def _unread_filter(user: User):
    return Message.sender_id != user.id, Message.read_at.is_(None)


def inbox(db: Session, user: User) -> list[ConversationSummary]:
    mine = Conversation.student_id if user.role == Role.STUDENT else Conversation.counsellor_id
    convos = db.scalars(
        select(Conversation)
        .where(mine == user.id)
        .options(
            joinedload(Conversation.student),
            joinedload(Conversation.counsellor).selectinload(User.counsellor_profile),
        )
        .order_by(Conversation.updated_at.desc())
    ).all()
    if not convos:
        return []
    ids = [c.id for c in convos]

    # Last message per conversation (one query).
    latest = (
        select(Message.conversation_id, func.max(Message.created_at).label("at"))
        .where(Message.conversation_id.in_(ids))
        .group_by(Message.conversation_id)
        .subquery()
    )
    last_rows = db.scalars(
        select(Message).join(
            latest,
            (Message.conversation_id == latest.c.conversation_id) & (Message.created_at == latest.c.at),
        )
    ).all()
    last = {m.conversation_id: m for m in last_rows}

    # Unread counts (one query).
    unread = dict(
        db.execute(
            select(Message.conversation_id, func.count())
            .where(Message.conversation_id.in_(ids), *_unread_filter(user))
            .group_by(Message.conversation_id)
        ).all()
    )
    return [
        ConversationSummary(
            id=c.id,
            other=_person(c.other_party(user.id)),
            last_message=MessageOut.model_validate(last[c.id]) if c.id in last else None,
            unread=unread.get(c.id, 0),
            updated_at=c.updated_at,
        )
        for c in convos
    ]


def unread_count(db: Session, user: User) -> int:
    mine = Conversation.student_id if user.role == Role.STUDENT else Conversation.counsellor_id
    return (
        db.scalar(
            select(func.count())
            .select_from(Message)
            .join(Conversation, Conversation.id == Message.conversation_id)
            .where(mine == user.id, *_unread_filter(user))
        )
        or 0
    )


def start(db: Session, user: User, counsellor_id: str | None, student_id: str | None) -> Conversation:
    """Open (or reuse) the one conversation between a student and a counsellor.

    Students may message any active counsellor. Counsellors may only message a student who has
    (or had) a session with them.
    """
    if user.role == Role.STUDENT:
        if not counsellor_id:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose a counsellor.")
        other = db.get(User, counsellor_id)
        if other is None or other.role != Role.COUNSELLOR or not other.is_active:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Counsellor not found.")
        pair = (user.id, other.id)
    elif user.role == Role.COUNSELLOR:
        if not student_id:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Choose a student.")
        linked = db.scalar(
            select(Appointment.id).where(
                Appointment.counsellor_id == user.id, Appointment.student_id == student_id
            )
        )
        if linked is None:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "You can only message students who have booked with you."
            )
        pair = (student_id, user.id)
    else:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only students and counsellors use messages.")

    convo = db.scalars(
        select(Conversation).where(Conversation.student_id == pair[0], Conversation.counsellor_id == pair[1])
    ).first()
    if convo:
        return convo
    now = utcnow()
    convo = Conversation(
        id=new_id(), student_id=pair[0], counsellor_id=pair[1], created_at=now, updated_at=now
    )
    db.add(convo)
    db.commit()
    return convo


def detail(db: Session, conversation_id: str, user: User) -> ConversationDetail:
    """The conversation, its latest messages and the next booked session. Does not mark anything read."""
    convo = _load(db, conversation_id, user)
    recent = db.scalars(
        select(Message)
        .where(Message.conversation_id == convo.id)
        .order_by(Message.created_at.desc())
        .limit(HISTORY_LIMIT)
    ).all()
    messages = list(reversed(recent))
    unread = [m for m in messages if m.sender_id != user.id and m.read_at is None]

    next_session = db.scalars(
        select(Appointment)
        .where(
            Appointment.student_id == convo.student_id,
            Appointment.counsellor_id == convo.counsellor_id,
            Appointment.status == AppointmentStatus.SCHEDULED,
            Appointment.starts_at >= utcnow(),
        )
        .order_by(Appointment.starts_at)
    ).first()

    return ConversationDetail(
        id=convo.id,
        student_id=convo.student_id,
        counsellor_id=convo.counsellor_id,
        other=_person(convo.other_party(user.id)),
        messages=[MessageOut.model_validate(m) for m in messages],
        first_unread_id=unread[0].id if unread else None,
        unread_count=len(unread),
        next_session=SessionOut.model_validate(next_session) if next_session else None,
        presence=presence_of(convo.other_party(user.id).id),
    )


def mark_read(db: Session, conversation_id: str, user: User) -> tuple[Conversation, int]:
    convo = _load(db, conversation_id, user)
    result = db.execute(
        update(Message)
        .where(Message.conversation_id == convo.id, *_unread_filter(user))
        .values(read_at=utcnow())
    )
    db.commit()
    return convo, result.rowcount or 0


def _check_rate(user_id: str) -> None:
    now = time.monotonic()
    q = _sent[user_id]
    while q and now - q[0] > RATE_WINDOW:
        q.popleft()
    if len(q) >= RATE_LIMIT:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "You're sending messages very quickly. Please wait a moment."
        )
    q.append(now)


def send(db: Session, conversation_id: str, user: User, body: str) -> tuple[Conversation, Message]:
    convo = _load(db, conversation_id, user)
    _check_rate(user.id)
    now = utcnow()
    msg = Message(
        id=new_id(), conversation_id=convo.id, sender_id=user.id, body=body, created_at=now, read_at=None
    )
    db.add(msg)
    convo.updated_at = now
    db.commit()
    return convo, msg


def participants(convo: Conversation) -> list[str]:
    return [convo.student_id, convo.counsellor_id]
