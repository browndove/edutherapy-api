"""Leaderboard (opt-in, nicknames, habit points only) and profile photos."""

import base64
from datetime import timedelta

import pytest
from sqlalchemy import delete, text

from app.core.db import SessionLocal
from app.core.ids import new_id
from app.core.time import utcnow
from app.models import LeaderboardProfile, Reminder, Role, User, UserPhoto
from tests.conftest import needs_db
from tests.test_peer import _user, auth

pytestmark = needs_db
URL = "/api/v1/leaderboard"
JPEG = base64.b64encode(b"\xff\xd8\xff\xe0" + b"0" * 200).decode()


@pytest.fixture
def s():
    users = {
        "ama": _user(Role.STUDENT, "Ama Owusu"),
        "kojo": _user(Role.STUDENT, "Kojo Mensah"),
        "esi": _user(Role.STUDENT, "Esi Boateng"),
        "counsellor": _user(Role.COUNSELLOR, "Dr Mensah"),
    }
    with SessionLocal() as db:
        db.add_all(users.values())
        db.commit()
    yield users
    ids = [u.id for u in users.values()]
    with SessionLocal() as db:
        db.execute(delete(LeaderboardProfile).where(LeaderboardProfile.user_id.in_(ids)))
        db.execute(delete(UserPhoto).where(UserPhoto.user_id.in_(ids)))
        db.execute(delete(Reminder).where(Reminder.user_id.in_(ids)))
        db.execute(text('DELETE FROM "MoodEntry" WHERE "userId" = ANY(:ids)'), {"ids": ids})
        db.execute(delete(User).where(User.id.in_(ids)))
        db.commit()


def checkin(user: User, days_ago: int = 0) -> None:
    now = utcnow()
    day = (now - timedelta(days=days_ago)).date().isoformat()
    with SessionLocal() as db:
        db.execute(
            text(
                'INSERT INTO "MoodEntry" (id, "userId", day, mood, "createdAt", "updatedAt") '
                "VALUES (:id, :u, :d, 3, :n, :n)"
            ),
            {"id": new_id(), "u": user.id, "d": day, "n": now},
        )
        db.commit()


def done_reminders(user: User, n: int) -> None:
    now = utcnow()
    with SessionLocal() as db:
        for _ in range(n):
            db.add(
                Reminder(
                    id=new_id(),
                    user_id=user.id,
                    created_by_id=user.id,
                    title="x",
                    note="",
                    due_at=now,
                    done=True,
                    done_at=now,
                    created_at=now,
                    updated_at=now,
                )
            )
        db.commit()


def test_opt_in_nicknames_and_points(client, s):
    ama, kojo, esi = s["ama"], s["kojo"], s["esi"]
    checkin(ama)
    done_reminders(ama, 5)  # capped at 3 a day -> 15
    checkin(kojo)

    # Before joining you see your own points but aren't ranked, and others can't see you.
    board = client.get(URL, headers=auth(ama)).json()
    assert board["joined"] is False and board["me"]["rank"] is None
    assert board["me"]["today"] == 25
    assert all(e["nickname"] != "Ama Owusu" for e in board["entries"])

    r = client.put(f"{URL}/me", json={"nickname": "Calm Panda", "showPhoto": False}, headers=auth(ama))
    assert r.status_code == 200, r.text
    client.put(f"{URL}/me", json={"nickname": "River"}, headers=auth(kojo))

    board = client.get(URL, headers=auth(esi)).json()
    mine = [e for e in board["entries"] if e["nickname"] in ("Calm Panda", "River")]
    assert [e["nickname"] for e in mine] == ["Calm Panda", "River"]
    assert mine[0]["points"] >= 25
    # Real names never appear; esi (not joined) isn't listed.
    dump = str(board)
    assert "Ama Owusu" not in dump and "Kojo Mensah" not in dump and "Esi Boateng" not in dump


def test_nickname_rules(client, s):
    ama, kojo = s["ama"], s["kojo"]
    assert client.put(f"{URL}/me", json={"nickname": "Star"}, headers=auth(ama)).status_code == 200
    assert client.put(f"{URL}/me", json={"nickname": "star"}, headers=auth(kojo)).status_code == 409
    assert client.put(f"{URL}/me", json={"nickname": "Kojo Mensah"}, headers=auth(kojo)).status_code == 422
    assert client.put(f"{URL}/me", json={"nickname": "<b>"}, headers=auth(kojo)).status_code == 422
    # Leaving frees you from the board.
    assert client.delete(f"{URL}/me", headers=auth(ama)).status_code == 204
    assert client.get(URL, headers=auth(ama)).json()["joined"] is False


def test_photo_shows_only_when_allowed(client, s):
    ama = s["ama"]
    assert (
        client.put(
            "/api/v1/me/photo", json={"contentType": "image/jpeg", "data": JPEG}, headers=auth(ama)
        ).status_code
        == 204
    )
    client.put(f"{URL}/me", json={"nickname": "Sunny", "showPhoto": True}, headers=auth(ama))
    entry = next(e for e in client.get(URL, headers=auth(ama)).json()["entries"] if e["isMe"])
    assert entry["photoId"] == ama.id
    client.put(f"{URL}/me", json={"nickname": "Sunny", "showPhoto": False}, headers=auth(ama))
    entry = next(e for e in client.get(URL, headers=auth(ama)).json()["entries"] if e["isMe"])
    assert entry["photoId"] is None


def test_photo_validation(client, s):
    h = auth(s["ama"])
    fake = base64.b64encode(b"<svg></svg>").decode()
    assert (
        client.put(
            "/api/v1/me/photo", json={"contentType": "image/jpeg", "data": fake}, headers=h
        ).status_code
        == 422
    )
    assert (
        client.put(
            "/api/v1/me/photo", json={"contentType": "image/svg+xml", "data": fake}, headers=h
        ).status_code
        == 422
    )
    assert client.delete("/api/v1/me/photo", headers=h).status_code == 204


def test_counsellors_have_no_leaderboard(client, s):
    assert client.get(URL, headers=auth(s["counsellor"])).status_code == 403
