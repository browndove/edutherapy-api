"""Messaging API: rules, unread counts, read receipts and live delivery.

Runs against the real database with throwaway users (ids start with "test_"), removed afterwards.
"""

from datetime import timedelta

import pytest
from sqlalchemy import delete
from starlette.websockets import WebSocketDisconnect

from app.core.db import SessionLocal
from app.core.ids import new_id
from app.core.security import create_token
from app.core.time import utcnow
from app.models import Appointment, AppointmentStatus, Conversation, Message, Role, SessionType, User
from tests.conftest import needs_db

pytestmark = needs_db


def _user(role: Role, name: str) -> User:
    now = utcnow()
    return User(
        id=f"test_{new_id()}",
        email=f"{new_id()}@test.local",
        password_hash="",
        full_name=name,
        role=role,
        is_active=True,
        must_change_password=False,
        created_at=now,
        updated_at=now,
    )


@pytest.fixture
def people():
    users = {
        "student": _user(Role.STUDENT, "Test Student"),
        "other_student": _user(Role.STUDENT, "Other Student"),
        "counsellor": _user(Role.COUNSELLOR, "Test Counsellor"),
        "admin": _user(Role.ADMIN, "Test Admin"),
    }
    with SessionLocal() as db:
        db.add_all(users.values())
        db.commit()
    yield users
    ids = [u.id for u in users.values()]
    with SessionLocal() as db:
        convo_ids = [
            c.id
            for c in db.query(Conversation).filter(
                Conversation.student_id.in_(ids) | Conversation.counsellor_id.in_(ids)
            )
        ]
        db.execute(delete(Message).where(Message.conversation_id.in_(convo_ids)))
        db.execute(delete(Conversation).where(Conversation.id.in_(convo_ids)))
        db.execute(delete(Appointment).where(Appointment.student_id.in_(ids)))
        db.execute(delete(User).where(User.id.in_(ids)))
        db.commit()


def auth(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_token(user.id, user.role.value, user.full_name)}"}


def start(client, student, counsellor) -> str:
    r = client.post("/api/v1/conversations", json={"counsellorId": counsellor.id}, headers=auth(student))
    assert r.status_code == 200, r.text
    return r.json()["id"]


def test_student_starts_one_conversation_per_counsellor(client, people):
    first = start(client, people["student"], people["counsellor"])
    again = start(client, people["student"], people["counsellor"])
    assert first == again


def test_student_cannot_message_a_non_counsellor(client, people):
    r = client.post(
        "/api/v1/conversations",
        json={"counsellorId": people["other_student"].id},
        headers=auth(people["student"]),
    )
    assert r.status_code == 404


def test_counsellor_needs_a_booking_to_message_a_student(client, people):
    s, c = people["student"], people["counsellor"]
    r = client.post("/api/v1/conversations", json={"studentId": s.id}, headers=auth(c))
    assert r.status_code == 403
    with SessionLocal() as db:
        now = utcnow()
        db.add(
            Appointment(
                id=new_id(),
                student_id=s.id,
                counsellor_id=c.id,
                starts_at=now + timedelta(days=1),
                ends_at=now + timedelta(days=1, hours=1),
                session_type=SessionType.VIDEO,
                status=AppointmentStatus.SCHEDULED,
                meeting_link=None,
            )
        )
        db.commit()
    r = client.post("/api/v1/conversations", json={"studentId": s.id}, headers=auth(c))
    assert r.status_code == 200
    detail = client.get(f"/api/v1/conversations/{r.json()['id']}", headers=auth(c)).json()
    assert detail["nextSession"]["sessionType"] == "VIDEO"


def test_outsiders_and_admins_cannot_read(client, people):
    cid = start(client, people["student"], people["counsellor"])
    assert (
        client.get(f"/api/v1/conversations/{cid}", headers=auth(people["other_student"])).status_code == 404
    )
    assert client.get("/api/v1/conversations", headers=auth(people["admin"])).status_code == 403
    assert (
        client.get("/api/v1/conversations/does-not-exist", headers=auth(people["student"])).status_code == 404
    )


def test_send_unread_and_read_receipts(client, people):
    s, c = people["student"], people["counsellor"]
    cid = start(client, s, c)
    r = client.post(
        f"/api/v1/conversations/{cid}/messages", json={"body": "  Hello there  "}, headers=auth(s)
    )
    assert r.status_code == 201 and r.json()["body"] == "Hello there" and r.json()["createdAt"].endswith("Z")

    inbox = client.get("/api/v1/conversations", headers=auth(c)).json()
    row = next(i for i in inbox if i["id"] == cid)
    assert (
        row["unread"] == 1
        and row["lastMessage"]["body"] == "Hello there"
        and row["other"]["fullName"] == s.full_name
    )
    assert client.get("/api/v1/messages/unread-count", headers=auth(c)).json() == {"count": 1}

    detail = client.get(f"/api/v1/conversations/{cid}", headers=auth(c)).json()
    assert detail["unreadCount"] == 1 and detail["firstUnreadId"] == detail["messages"][0]["id"]

    assert client.post(f"/api/v1/conversations/{cid}/read", headers=auth(c)).status_code == 204
    assert client.get("/api/v1/messages/unread-count", headers=auth(c)).json() == {"count": 0}
    mine = client.get(f"/api/v1/conversations/{cid}", headers=auth(s)).json()["messages"][0]
    assert mine["readAt"] is not None


def test_message_validation(client, people):
    s = people["student"]
    cid = start(client, s, people["counsellor"])
    assert (
        client.post(
            f"/api/v1/conversations/{cid}/messages", json={"body": "   "}, headers=auth(s)
        ).status_code
        == 422
    )
    long = client.post(f"/api/v1/conversations/{cid}/messages", json={"body": "a" * 2500}, headers=auth(s))
    assert long.status_code == 201 and len(long.json()["body"]) == 2000


def test_live_delivery_over_websocket(client, people):
    s, c = people["student"], people["counsellor"]
    cid = start(client, s, c)
    ticket = client.post("/api/v1/ws-ticket", headers=auth(c)).json()["ticket"]
    with client.websocket_connect(f"/api/v1/ws?ticket={ticket}") as ws:
        ws.send_text("ping")
        assert ws.receive_json() == {"type": "pong"}
        client.post(f"/api/v1/conversations/{cid}/messages", json={"body": "Are you there?"}, headers=auth(s))
        event = ws.receive_json()
        assert event["type"] == "message" and event["conversationId"] == cid
        assert event["message"]["body"] == "Are you there?"


def test_websocket_rejects_bad_ticket(client, people):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/v1/ws?ticket=nonsense") as ws:
            ws.receive_json()


def test_presence_online_offline_and_last_seen(client, people):
    s, c = people["student"], people["counsellor"]
    cid = start(client, s, c)
    assert client.get(f"/api/v1/conversations/{cid}", headers=auth(s)).json()["presence"]["online"] is False

    s_ticket = client.post("/api/v1/ws-ticket", headers=auth(s)).json()["ticket"]
    with client.websocket_connect(f"/api/v1/ws?ticket={s_ticket}") as student_ws:
        c_ticket = client.post("/api/v1/ws-ticket", headers=auth(c)).json()["ticket"]
        with client.websocket_connect(f"/api/v1/ws?ticket={c_ticket}"):
            event = student_ws.receive_json()  # the student hears the counsellor come online
            assert event == {"type": "presence", "userId": c.id, "online": True, "lastSeenAt": None}
            detail = client.get(f"/api/v1/conversations/{cid}", headers=auth(s)).json()
            assert detail["presence"]["online"] is True
        gone = student_ws.receive_json()  # ...and go offline, with a last-seen time
        assert gone["type"] == "presence" and gone["online"] is False and gone["lastSeenAt"].endswith("Z")
    detail = client.get(f"/api/v1/conversations/{cid}", headers=auth(s)).json()
    assert detail["presence"]["online"] is False and detail["presence"]["lastSeenAt"]
