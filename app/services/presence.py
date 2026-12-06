"""Online status: who has EduTherapy open, and who should hear about changes.

People only see the status of someone they have a chat with. Blocking (either way) hides it.
"""

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.realtime import hub
from app.models import Block, Conversation, PeerConversation, PeerStatus
from app.schemas.messaging import PresenceOut


def presence_of(user_id: str, hidden: bool = False) -> PresenceOut:
    if hidden:
        return PresenceOut()
    return PresenceOut(
        online=hub.online(user_id), last_seen_at=None if hub.online(user_id) else hub.last_seen(user_id)
    )


def contacts(db: Session, user_id: str) -> list[str]:
    """Everyone who has a chat with this user (counsellor chats and accepted student chats), minus blocks."""
    ids: set[str] = set()
    for c in db.scalars(
        select(Conversation).where(
            or_(Conversation.student_id == user_id, Conversation.counsellor_id == user_id)
        )
    ):
        ids.add(c.counsellor_id if c.student_id == user_id else c.student_id)
    for c in db.scalars(
        select(PeerConversation).where(
            or_(PeerConversation.user_a_id == user_id, PeerConversation.user_b_id == user_id),
            PeerConversation.status == PeerStatus.ACCEPTED,
        )
    ):
        ids.add(c.other_id(user_id))
    if not ids:
        return []
    blocked = set(
        db.scalars(
            select(Block.blocked_id).where(Block.blocker_id == user_id, Block.blocked_id.in_(ids))
        ).all()
    ) | set(
        db.scalars(
            select(Block.blocker_id).where(Block.blocked_id == user_id, Block.blocker_id.in_(ids))
        ).all()
    )
    return sorted(ids - blocked)


def event(user_id: str) -> dict:
    p = presence_of(user_id)
    return {"type": "presence", "userId": user_id, **p.model_dump(mode="json", by_alias=True)}
