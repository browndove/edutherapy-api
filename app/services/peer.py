"""Student-to-student chats.

Rules:
- Only students. A chat starts as a request (by the other student's email or student ID) and
  messages only go through after they accept.
- Asking never reveals whether an account exists: the answer is always the same.
- A declined request is silent and can't be re-sent by the same person.
- Blocking stops requests and messages in both directions; the other student is only told
  "You can't message this person".
"""

import time
from collections import defaultdict, deque

from fastapi import HTTPException, status
from sqlalchemy import and_, delete, func, or_, select, update
from sqlalchemy.orm import Session, joinedload

from app.core.ids import new_id
from app.core.time import utcnow
from app.models import Block, PeerConversation, PeerMessage, PeerStatus, Role, User
from app.schemas.messaging import MessageOut, PersonOut
from app.schemas.peer import IncomingRequest, PeerChatDetail, PeerChatSummary, PeerInbox
from app.services.messaging import HISTORY_LIMIT, _check_rate

REQUEST_LIMIT = 10  # requests
REQUEST_WINDOW = 3600.0  # per hour
_requests: dict[str, deque[float]] = defaultdict(deque)


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "Chat not found.")


def _cant_message() -> HTTPException:
    return HTTPException(status.HTTP_403_FORBIDDEN, "You can't message this person.")


def _person(user: User) -> PersonOut:
    # Students see each other's names only; student numbers stay private.
    return PersonOut(id=user.id, full_name=user.full_name, role=user.role, subtitle="Student")


def _pair(a: str, b: str) -> tuple[str, str]:
    return (a, b) if a < b else (b, a)


def _blocked(db: Session, blocker: str, blocked: str) -> bool:
    return (
        db.scalar(select(Block.id).where(Block.blocker_id == blocker, Block.blocked_id == blocked))
        is not None
    )


def _either_blocked(db: Session, a: str, b: str) -> bool:
    return _blocked(db, a, b) or _blocked(db, b, a)


def _require_student(user: User) -> None:
    if user.role != Role.STUDENT:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Chats between students are for students only.")


def _check_request_rate(user_id: str) -> None:
    now = time.monotonic()
    q = _requests[user_id]
    while q and now - q[0] > REQUEST_WINDOW:
        q.popleft()
    if len(q) >= REQUEST_LIMIT:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "You've sent a lot of requests. Please try again later."
        )
    q.append(now)


def _load(db: Session, chat_id: str, me: User) -> PeerConversation:
    convo = db.scalars(
        select(PeerConversation)
        .where(PeerConversation.id == chat_id)
        .options(joinedload(PeerConversation.user_a), joinedload(PeerConversation.user_b))
    ).first()
    if convo is None or not convo.includes(me.id):
        raise _not_found()
    return convo


def _find_student(db: Session, identifier: str) -> User | None:
    ident = identifier.strip()
    if "@" in ident:
        cond = func.lower(User.email) == ident.lower()
    else:
        cond = func.upper(User.student_number) == ident.upper()
    return db.scalars(
        select(User).where(
            cond, User.role == Role.STUDENT, User.is_active.is_(True), User.password_hash != ""
        )
    ).first()


def request_chat(db: Session, me: User, identifier: str, note: str) -> str | None:
    """Ask another student to chat. Returns the id of whoever should be notified live, or None.

    Every path returns normally, so the caller always gives the same answer.
    """
    _require_student(me)
    _check_request_rate(me.id)
    target = _find_student(db, identifier)
    if target is None or target.id == me.id or _either_blocked(db, me.id, target.id):
        return None

    a, b = _pair(me.id, target.id)
    convo = db.scalars(
        select(PeerConversation).where(PeerConversation.user_a_id == a, PeerConversation.user_b_id == b)
    ).first()
    now = utcnow()
    if convo is None:
        db.add(
            PeerConversation(
                id=new_id(),
                user_a_id=a,
                user_b_id=b,
                requested_by_id=me.id,
                status=PeerStatus.PENDING,
                note=note,
                created_at=now,
                updated_at=now,
            )
        )
    elif convo.status == PeerStatus.PENDING and convo.requested_by_id == target.id:
        # They already asked me: asking back is the same as accepting.
        convo.status, convo.accepted_at, convo.updated_at = PeerStatus.ACCEPTED, now, now
    elif convo.status == PeerStatus.DECLINED and convo.requested_by_id == target.id:
        # I declined them before and now I'm the one asking: a fresh request from me.
        convo.status, convo.requested_by_id, convo.note, convo.updated_at = (
            PeerStatus.PENDING,
            me.id,
            note,
            now,
        )
    else:
        # Already chatting, already asked, or I was declined: nothing changes.
        return None
    db.commit()
    return target.id


def inbox(db: Session, me: User) -> PeerInbox:
    _require_student(me)
    mine = or_(PeerConversation.user_a_id == me.id, PeerConversation.user_b_id == me.id)
    convos = db.scalars(
        select(PeerConversation)
        .where(mine, PeerConversation.status.in_([PeerStatus.ACCEPTED, PeerStatus.PENDING]))
        .options(joinedload(PeerConversation.user_a), joinedload(PeerConversation.user_b))
        .order_by(PeerConversation.updated_at.desc())
    ).all()
    blocked_ids = set(db.scalars(select(Block.blocked_id).where(Block.blocker_id == me.id)))

    accepted = [c for c in convos if c.status == PeerStatus.ACCEPTED]
    requests = [
        IncomingRequest(id=c.id, sender=_person(c.other_party(me.id)), note=c.note, created_at=c.created_at)
        for c in convos
        if c.status == PeerStatus.PENDING
        and c.requested_by_id != me.id
        and c.other_id(me.id) not in blocked_ids
    ]
    if not accepted:
        return PeerInbox(chats=[], requests=requests)

    ids = [c.id for c in accepted]
    latest = (
        select(PeerMessage.conversation_id, func.max(PeerMessage.created_at).label("at"))
        .where(PeerMessage.conversation_id.in_(ids))
        .group_by(PeerMessage.conversation_id)
        .subquery()
    )
    last = {
        m.conversation_id: m
        for m in db.scalars(
            select(PeerMessage).join(
                latest,
                and_(
                    PeerMessage.conversation_id == latest.c.conversation_id,
                    PeerMessage.created_at == latest.c.at,
                ),
            )
        )
    }
    unread = dict(
        db.execute(
            select(PeerMessage.conversation_id, func.count())
            .where(
                PeerMessage.conversation_id.in_(ids),
                PeerMessage.sender_id != me.id,
                PeerMessage.read_at.is_(None),
            )
            .group_by(PeerMessage.conversation_id)
        ).all()
    )
    chats = [
        PeerChatSummary(
            id=c.id,
            other=_person(c.other_party(me.id)),
            last_message=MessageOut.model_validate(last[c.id]) if c.id in last else None,
            unread=0 if c.other_id(me.id) in blocked_ids else unread.get(c.id, 0),
            updated_at=c.updated_at,
            blocked_by_me=c.other_id(me.id) in blocked_ids,
        )
        for c in accepted
    ]
    return PeerInbox(chats=chats, requests=requests)


def _incoming_pending(db: Session, chat_id: str, me: User) -> PeerConversation:
    convo = _load(db, chat_id, me)
    if convo.status != PeerStatus.PENDING or convo.requested_by_id == me.id:
        raise _not_found()
    return convo


def accept(db: Session, chat_id: str, me: User) -> PeerConversation:
    _require_student(me)
    convo = _incoming_pending(db, chat_id, me)
    if _either_blocked(db, me.id, convo.other_id(me.id)):
        raise _cant_message()
    now = utcnow()
    convo.status, convo.accepted_at, convo.updated_at = PeerStatus.ACCEPTED, now, now
    db.commit()
    return convo


def decline(db: Session, chat_id: str, me: User) -> None:
    _require_student(me)
    convo = _incoming_pending(db, chat_id, me)
    convo.status, convo.updated_at = PeerStatus.DECLINED, utcnow()
    db.commit()


def detail(db: Session, chat_id: str, me: User) -> PeerChatDetail:
    _require_student(me)
    convo = _load(db, chat_id, me)
    if convo.status != PeerStatus.ACCEPTED:
        raise _not_found()
    other_id = convo.other_id(me.id)
    recent = db.scalars(
        select(PeerMessage)
        .where(PeerMessage.conversation_id == convo.id)
        .order_by(PeerMessage.created_at.desc())
        .limit(HISTORY_LIMIT)
    ).all()
    messages = list(reversed(recent))
    unread = [m for m in messages if m.sender_id != me.id and m.read_at is None]
    blocked_by_me = _blocked(db, me.id, other_id)
    return PeerChatDetail(
        id=convo.id,
        other=_person(convo.other_party(me.id)),
        messages=[MessageOut.model_validate(m) for m in messages],
        first_unread_id=unread[0].id if unread else None,
        unread_count=len(unread),
        blocked_by_me=blocked_by_me,
        can_message=not (blocked_by_me or _blocked(db, other_id, me.id)),
    )


def mark_read(db: Session, chat_id: str, me: User) -> tuple[PeerConversation, int]:
    _require_student(me)
    convo = _load(db, chat_id, me)
    if convo.status != PeerStatus.ACCEPTED:
        raise _not_found()
    result = db.execute(
        update(PeerMessage)
        .where(
            PeerMessage.conversation_id == convo.id,
            PeerMessage.sender_id != me.id,
            PeerMessage.read_at.is_(None),
        )
        .values(read_at=utcnow())
    )
    db.commit()
    return convo, result.rowcount or 0


def send(db: Session, chat_id: str, me: User, body: str) -> tuple[PeerConversation, PeerMessage]:
    _require_student(me)
    convo = _load(db, chat_id, me)
    if convo.status != PeerStatus.ACCEPTED:
        raise _not_found()
    if _either_blocked(db, me.id, convo.other_id(me.id)):
        raise _cant_message()
    _check_rate(me.id)
    now = utcnow()
    msg = PeerMessage(
        id=new_id(), conversation_id=convo.id, sender_id=me.id, body=body, created_at=now, read_at=None
    )
    db.add(msg)
    convo.updated_at = now
    db.commit()
    return convo, msg


def block(db: Session, me: User, user_id: str) -> None:
    _require_student(me)
    target = db.get(User, user_id)
    if target is None or target.role != Role.STUDENT or target.id == me.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Student not found.")
    if not _blocked(db, me.id, target.id):
        db.add(Block(id=new_id(), blocker_id=me.id, blocked_id=target.id, created_at=utcnow()))
    # A waiting request from them is declined as well.
    a, b = _pair(me.id, target.id)
    db.execute(
        update(PeerConversation)
        .where(
            PeerConversation.user_a_id == a,
            PeerConversation.user_b_id == b,
            PeerConversation.status == PeerStatus.PENDING,
            PeerConversation.requested_by_id == target.id,
        )
        .values(status=PeerStatus.DECLINED, updated_at=utcnow())
    )
    db.commit()


def unblock(db: Session, me: User, user_id: str) -> None:
    _require_student(me)
    db.execute(delete(Block).where(Block.blocker_id == me.id, Block.blocked_id == user_id))
    db.commit()


def unread_count(db: Session, me: User) -> int:
    """Unread messages from other students (not counting blocked people) plus chat requests waiting for me."""
    if me.role != Role.STUDENT:
        return 0
    blocked = select(Block.blocked_id).where(Block.blocker_id == me.id)
    mine = or_(PeerConversation.user_a_id == me.id, PeerConversation.user_b_id == me.id)
    messages = db.scalar(
        select(func.count())
        .select_from(PeerMessage)
        .join(PeerConversation, PeerConversation.id == PeerMessage.conversation_id)
        .where(
            mine,
            PeerConversation.status == PeerStatus.ACCEPTED,
            PeerMessage.sender_id != me.id,
            PeerMessage.read_at.is_(None),
            PeerMessage.sender_id.not_in(blocked),
        )
    )
    requests = db.scalar(
        select(func.count())
        .select_from(PeerConversation)
        .where(
            mine,
            PeerConversation.status == PeerStatus.PENDING,
            PeerConversation.requested_by_id != me.id,
            PeerConversation.requested_by_id.not_in(blocked),
        )
    )
    return (messages or 0) + (requests or 0)


def participants(convo: PeerConversation) -> list[str]:
    return [convo.user_a_id, convo.user_b_id]
