from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.core.db import SessionLocal
from app.core.security import create_token
from app.models import Role, User
from tests.conftest import needs_db


def _demo(role: Role) -> User:
    with SessionLocal() as db:
        user = db.scalars(select(User).where(User.role == role, User.is_active.is_(True))).first()
        assert user, f"no active {role} user; run `npm run db:seed` in the Next.js app"
        return user


@needs_db
def test_health(client):
    r = client.get("/api/v1/health")
    assert r.status_code == 200 and r.json() == {"status": "ok", "database": "ok"}


@needs_db
def test_me_requires_login(client):
    assert client.get("/api/v1/me").status_code == 401


@needs_db
def test_me_with_bearer_token(client):
    u = _demo(Role.STUDENT)
    r = client.get(
        "/api/v1/me", headers={"Authorization": f"Bearer {create_token(u.id, 'STUDENT', u.full_name)}"}
    )
    assert r.status_code == 200
    body = r.json()
    assert (
        body["id"] == u.id and body["role"] == "STUDENT" and "fullName" in body and "passwordHash" not in body
    )


@needs_db
def test_me_with_website_cookie(client):
    u = _demo(Role.COUNSELLOR)
    client.cookies.set("et_session", create_token(u.id, "COUNSELLOR", u.full_name))
    assert client.get("/api/v1/me").json()["email"] == u.email


@needs_db
def test_token_from_before_password_change_is_rejected(client, monkeypatch):
    u = _demo(Role.STUDENT)
    token = create_token(u.id, "STUDENT", u.full_name)
    future = datetime.now(UTC).replace(tzinfo=None) + timedelta(minutes=5)
    original = SessionLocal.class_.get

    def get_with_recent_change(self, model, ident, *a, **kw):
        obj = original(self, model, ident, *a, **kw)
        if model is User and obj is not None:
            obj.password_changed_at = future
        return obj

    monkeypatch.setattr(SessionLocal.class_, "get", get_with_recent_change)
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


@needs_db
def test_counsellors_list(client):
    u = _demo(Role.STUDENT)
    r = client.get(
        "/api/v1/counsellors",
        headers={"Authorization": f"Bearer {create_token(u.id, 'STUDENT', u.full_name)}"},
    )
    assert r.status_code == 200
    rows = r.json()
    assert rows and all({"id", "fullName", "specialization"} <= row.keys() for row in rows)
