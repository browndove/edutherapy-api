"""JSON for messaging (camelCase, like the website)."""

from pydantic import Field, field_validator

from app.core.time import UtcDatetime
from app.models import Role, SessionType
from app.schemas.user import ApiModel

MAX_MESSAGE_LENGTH = 2000


class PersonOut(ApiModel):
    id: str
    full_name: str
    role: Role
    subtitle: str = ""


class PresenceOut(ApiModel):
    """Whether someone has EduTherapy open right now, or when they were last seen (if known)."""

    online: bool = False
    last_seen_at: UtcDatetime | None = None


class MessageOut(ApiModel):
    id: str
    conversation_id: str
    sender_id: str
    body: str
    created_at: UtcDatetime
    read_at: UtcDatetime | None = None


class ConversationSummary(ApiModel):
    id: str
    other: PersonOut
    last_message: MessageOut | None = None
    unread: int = 0
    updated_at: UtcDatetime


class SessionOut(ApiModel):
    id: str
    starts_at: UtcDatetime
    ends_at: UtcDatetime
    session_type: SessionType
    meeting_link: str | None = None


class ConversationDetail(ApiModel):
    id: str
    student_id: str
    counsellor_id: str
    other: PersonOut
    messages: list[MessageOut]
    first_unread_id: str | None = None
    unread_count: int = 0
    next_session: SessionOut | None = None
    presence: PresenceOut = PresenceOut()


class StartConversationIn(ApiModel):
    """Students send counsellorId; counsellors send studentId."""

    counsellor_id: str | None = None
    student_id: str | None = None


class StartConversationOut(ApiModel):
    id: str


class SendMessageIn(ApiModel):
    body: str = Field(min_length=1, max_length=MAX_MESSAGE_LENGTH * 2)

    @field_validator("body")
    @classmethod
    def _clean(cls, v: str) -> str:
        v = v.strip()[:MAX_MESSAGE_LENGTH]
        if not v:
            raise ValueError("Message is empty.")
        return v


class UnreadCountOut(ApiModel):
    count: int
