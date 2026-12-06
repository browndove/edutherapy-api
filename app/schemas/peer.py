"""JSON for student-to-student chats."""

from typing import Literal

from pydantic import Field, field_validator, model_validator

from app.core.time import UtcDatetime
from app.schemas.messaging import MessageOut, PersonOut, PresenceOut
from app.schemas.user import ApiModel


class PeerRequestIn(ApiModel):
    """Who to ask: a student picked from name search (userId), or their university email or student ID.
    An optional short note says who you are."""

    user_id: str | None = None
    identifier: str = Field(default="", max_length=200)
    note: str = Field(default="", max_length=400)

    @field_validator("identifier")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()

    @model_validator(mode="after")
    def _one_target(self) -> "PeerRequestIn":
        if not self.user_id and len(self.identifier) < 3:
            raise ValueError("Choose a student, or enter their university email or student ID.")
        return self

    @field_validator("note")
    @classmethod
    def _note(cls, v: str) -> str:
        return v.strip()[:200]


class PeerRequestSent(ApiModel):
    """Always the same answer, so nobody can use requests to find out who has an account."""

    message: str = (
        "If a student with those details uses EduTherapy, they'll see your request. "
        "You'll be able to chat once they accept."
    )


class IncomingRequest(ApiModel):
    id: str
    sender: PersonOut
    note: str = ""
    created_at: UtcDatetime


class PeerChatSummary(ApiModel):
    id: str
    other: PersonOut
    last_message: MessageOut | None = None
    unread: int = 0
    updated_at: UtcDatetime
    blocked_by_me: bool = False


class PeerInbox(ApiModel):
    chats: list[PeerChatSummary]
    requests: list[IncomingRequest]


class PeerChatDetail(ApiModel):
    id: str
    other: PersonOut
    messages: list[MessageOut]
    first_unread_id: str | None = None
    unread_count: int = 0
    blocked_by_me: bool = False
    can_message: bool = True
    presence: PresenceOut = PresenceOut()


class StudentMatch(ApiModel):
    """A name-search result. Names only: emails and student IDs are never shown to other students."""

    id: str
    full_name: str
    # none: you can ask. requested: you've asked (also shown if they declined, so declines stay private).
    # incoming: they've asked you. chatting: you already have a chat (chat_id is set).
    state: Literal["none", "requested", "incoming", "chatting"] = "none"
    chat_id: str | None = None
