"""Messaging: inbox, conversations, sending, read receipts and live updates."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status

from app.api.deps import CurrentUser, DbSession, require_roles
from app.core.config import get_settings
from app.core.db import SessionLocal
from app.core.realtime import hub
from app.core.security import create_ws_ticket, read_ws_ticket
from app.models import Role, User
from app.schemas.messaging import (
    ConversationDetail,
    ConversationSummary,
    MessageOut,
    SendMessageIn,
    StartConversationIn,
    StartConversationOut,
    UnreadCountOut,
)
from app.services import messaging, peer, presence

router = APIRouter(tags=["messages"])
Chatter = Annotated[User, Depends(require_roles(Role.STUDENT, Role.COUNSELLOR))]
ALIASES = {"response_model_by_alias": True}


@router.get("/conversations", response_model=list[ConversationSummary], **ALIASES)
def list_conversations(db: DbSession, user: Chatter):
    """Your conversations, most recent first, with the last message and unread count."""
    return messaging.inbox(db, user)


@router.post("/conversations", response_model=StartConversationOut, status_code=status.HTTP_200_OK, **ALIASES)
def start_conversation(payload: StartConversationIn, db: DbSession, user: Chatter):
    """Open the conversation with a counsellor (students) or a booked student (counsellors)."""
    convo = messaging.start(db, user, payload.counsellor_id, payload.student_id)
    return StartConversationOut(id=convo.id)


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail, **ALIASES)
def get_conversation(conversation_id: str, db: DbSession, user: Chatter):
    """Messages (latest 300, oldest first), unread marker and the next booked session."""
    return messaging.detail(db, conversation_id, user)


@router.post("/conversations/{conversation_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_conversation_read(conversation_id: str, db: DbSession, user: Chatter) -> None:
    """Mark the other person's messages as read and tell them (blue ticks)."""
    convo, changed = messaging.mark_read(db, conversation_id, user)
    if changed:
        await hub.send_to_users(
            messaging.participants(convo), {"type": "read", "conversationId": convo.id, "by": user.id}
        )


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=MessageOut,
    status_code=status.HTTP_201_CREATED,
    **ALIASES,
)
async def send_message(conversation_id: str, payload: SendMessageIn, db: DbSession, user: Chatter):
    """Send a message (1 to 2000 characters). Both people get it live if they're online."""
    convo, msg = messaging.send(db, conversation_id, user, payload.body)
    out = MessageOut.model_validate(msg)
    await hub.send_to_users(
        messaging.participants(convo),
        {
            "type": "message",
            "conversationId": convo.id,
            "senderName": user.full_name,
            "message": out.model_dump(mode="json", by_alias=True),
        },
    )
    return out


@router.get("/messages/unread-count", response_model=UnreadCountOut, **ALIASES)
def get_unread_count(db: DbSession, user: CurrentUser):
    """Unread messages in all your chats, plus student chat requests waiting for you (0 for admins)."""
    if user.role not in (Role.STUDENT, Role.COUNSELLOR):
        return UnreadCountOut(count=0)
    return UnreadCountOut(count=messaging.unread_count(db, user) + peer.unread_count(db, user))


@router.post("/ws-ticket")
def ws_ticket(user: Chatter) -> dict[str, str]:
    """A 60-second ticket for opening the live-updates WebSocket."""
    return {"ticket": create_ws_ticket(user.id)}


@router.websocket("/ws")
async def live_updates(ws: WebSocket, ticket: str = Query("")):
    """Live events: {"type": "message", ...} and {"type": "read", ...}. Open with ?ticket=..."""
    origin = (ws.headers.get("origin") or "").rstrip("/")
    if origin and origin not in get_settings().origins:
        await ws.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    user_id = read_ws_ticket(ticket)
    if user_id:
        with SessionLocal() as db:
            user = db.get(User, user_id)
            if user is None or not user.is_active:
                user_id = None
    if not user_id:
        await ws.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await ws.accept()
    if await hub.connect(user_id, ws):
        await _announce(user_id)
    try:
        while True:
            # Clients may send "ping" to keep proxies from closing an idle socket.
            if await ws.receive_text() == "ping":
                await ws.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        if await hub.disconnect(user_id, ws):
            await _announce(user_id)


async def _announce(user_id: str) -> None:
    """Tell this user's chat contacts that they came online or went offline."""
    with SessionLocal() as db:
        targets = presence.contacts(db, user_id)
    if targets:
        await hub.send_to_users(targets, presence.event(user_id))
