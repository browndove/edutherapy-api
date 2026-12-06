"""Shared request dependencies: database session, logged-in user, role checks."""

from collections.abc import Callable
from datetime import UTC
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.security import decode_token
from app.models import Role, User

DbSession = Annotated[Session, Depends(get_db)]
_bearer = HTTPBearer(auto_error=False)


def current_user(
    request: Request,
    db: DbSession,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    """The logged-in user, from an `Authorization: Bearer` header or the website's session cookie.

    Same rules as the website (src/lib/auth.ts): deactivated accounts and logins made before a
    password change count as logged out.
    """
    raw = creds.credentials if creds else request.cookies.get(get_settings().session_cookie)
    data = decode_token(raw) if raw else None
    unauthorized = HTTPException(
        status.HTTP_401_UNAUTHORIZED, "Please log in.", headers={"WWW-Authenticate": "Bearer"}
    )
    if data is None:
        raise unauthorized
    user = db.get(User, data.user_id)
    if user is None or not user.is_active:
        raise unauthorized
    if user.password_changed_at and data.issued_at is not None:
        # Prisma stores UTC without a time zone; read it as UTC. 1s margin: token times are whole seconds.
        changed_ms = user.password_changed_at.replace(tzinfo=UTC).timestamp() * 1000
        if data.issued_at * 1000 + 1000 < changed_ms:
            raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def require_roles(*roles: Role) -> Callable[[User], User]:
    """Dependency that only lets the given roles through, e.g. Depends(require_roles(Role.ADMIN))."""

    def check(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You don't have access to this.")
        return user

    return check
