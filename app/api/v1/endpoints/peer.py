"""Student-to-student chats: requests (need approval), messages, read receipts and blocking."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import DbSession, require_roles
from app.core.realtime import hub
from app.models import Role, User
from app.schemas.messaging import MessageOut, SendMessageIn, StartConversationOut
from app.schemas.peer import PeerChatDetail, PeerInbox, PeerRequestIn, PeerRequestSent, StudentMatch
from app.services import peer

router = APIRouter(prefix="/peer", tags=["student chats"])
Student = Annotated[User, Depends(require_roles(Role.STUDENT))]
ALIASES = {"response_model_by_alias": True}


@router.get("/chats", response_model=PeerInbox, **ALIASES)
def peer_inbox(db: DbSession, me: Student):
    """Your chats with other students, plus requests waiting for your answer."""
    return peer.inbox(db, me)


@router.get("/students", response_model=list[StudentMatch], **ALIASES)
def search_students(db: DbSession, me: Student, q: str = Query("", max_length=80)):
    """Find students by name (2+ characters, up to 8). Names only; blocked people never appear."""
    return peer.search_students(db, me, q)


@router.post("/requests", response_model=PeerRequestSent, status_code=status.HTTP_202_ACCEPTED, **ALIASES)
async def send_request(payload: PeerRequestIn, db: DbSession, me: Student):
    """Ask a student to chat: one picked from name search (userId), or by email / student ID.
    The answer is always the same."""
    notify = peer.request_chat(db, me, payload.identifier, payload.note, payload.user_id)
    if notify:
        await hub.send_to_users(
            [notify, me.id], {"type": "request", "from": me.id, "senderName": me.full_name}
        )
    return PeerRequestSent()


@router.post("/requests/{chat_id}/accept", response_model=StartConversationOut, **ALIASES)
async def accept_request(chat_id: str, db: DbSession, me: Student):
    convo = peer.accept(db, chat_id, me)
    await hub.send_to_users(
        peer.participants(convo),
        {"type": "request", "chatId": convo.id, "accepted": True, "from": me.id, "senderName": me.full_name},
    )
    return StartConversationOut(id=convo.id)


@router.post("/requests/{chat_id}/decline", status_code=status.HTTP_204_NO_CONTENT)
def decline_request(chat_id: str, db: DbSession, me: Student) -> None:
    """Say no. The other student is not told."""
    peer.decline(db, chat_id, me)


@router.get("/chats/{chat_id}", response_model=PeerChatDetail, **ALIASES)
def get_chat(chat_id: str, db: DbSession, me: Student):
    return peer.detail(db, chat_id, me)


@router.post(
    "/chats/{chat_id}/messages", response_model=MessageOut, status_code=status.HTTP_201_CREATED, **ALIASES
)
async def send_peer_message(chat_id: str, payload: SendMessageIn, db: DbSession, me: Student):
    convo, msg = peer.send(db, chat_id, me, payload.body)
    out = MessageOut.model_validate(msg)
    await hub.send_to_users(
        peer.participants(convo),
        {
            "type": "message",
            "chatId": convo.id,
            "senderName": me.full_name,
            "message": out.model_dump(mode="json", by_alias=True),
        },
    )
    return out


@router.post("/chats/{chat_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_peer_read(chat_id: str, db: DbSession, me: Student) -> None:
    convo, changed = peer.mark_read(db, chat_id, me)
    if changed:
        await hub.send_to_users(peer.participants(convo), {"type": "read", "chatId": convo.id, "by": me.id})


@router.post("/blocks/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def block_student(user_id: str, db: DbSession, me: Student) -> None:
    """Stop all requests and messages between you and this student."""
    peer.block(db, me, user_id)


@router.delete("/blocks/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def unblock_student(user_id: str, db: DbSession, me: Student) -> None:
    peer.unblock(db, me, user_id)
