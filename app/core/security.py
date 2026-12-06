"""Login tokens shared with the Next.js app (src/lib/token.ts).

The website signs an HS256 JWT with AUTH_SECRET and stores it in the et_session cookie.
Claims: userId, role, name, iat, exp. This module reads the same tokens, so one login works for both.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.config import get_settings

ALGORITHM = "HS256"
SESSION_DAYS = 7  # same as the website


@dataclass(frozen=True)
class TokenData:
    user_id: str
    role: str
    name: str
    issued_at: int | None


def decode_token(token: str) -> TokenData | None:
    """The token's contents, or None when it is missing, forged or expired."""
    try:
        payload = jwt.decode(token, get_settings().auth_secret, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None
    user_id, role = payload.get("userId"), payload.get("role")
    if not isinstance(user_id, str) or not isinstance(role, str):
        return None
    iat = payload.get("iat")
    return TokenData(
        user_id=user_id,
        role=role,
        name=str(payload.get("name") or ""),
        issued_at=iat if isinstance(iat, int) else None,
    )


def create_token(user_id: str, role: str, name: str) -> str:
    """Sign a token the website will also accept (used by API logins and tests)."""
    now = datetime.now(UTC)
    payload = {
        "userId": user_id,
        "role": role,
        "name": name,
        "iat": now,
        "exp": now + timedelta(days=SESSION_DAYS),
    }
    return jwt.encode(payload, get_settings().auth_secret, algorithm=ALGORITHM)


def verify_password(plain: str, hashed: str) -> bool:
    """Check a password against a bcrypt hash made by the website (bcryptjs, $2a$/$2b$)."""
    if not hashed:
        return False
    try:
        return bcrypt.checkpw(plain.encode(), hashed.encode())
    except ValueError:
        return False


WS_TICKET_SECONDS = 60


def create_ws_ticket(user_id: str) -> str:
    """A 60-second ticket for opening the WebSocket (browsers can't send headers on WebSockets)."""
    now = datetime.now(UTC)
    payload = {"userId": user_id, "typ": "ws", "iat": now, "exp": now + timedelta(seconds=WS_TICKET_SECONDS)}
    return jwt.encode(payload, get_settings().auth_secret, algorithm=ALGORITHM)


def read_ws_ticket(ticket: str) -> str | None:
    """The user id in a valid, unexpired WebSocket ticket, or None."""
    try:
        payload = jwt.decode(ticket, get_settings().auth_secret, algorithms=[ALGORITHM])
    except jwt.PyJWTError:
        return None
    if payload.get("typ") != "ws" or not isinstance(payload.get("userId"), str):
        return None
    return payload["userId"]
