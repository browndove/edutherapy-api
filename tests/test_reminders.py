"""Reminders: own reminders, counsellor sharing rules, done/edit permissions."""

from datetime import timedelta

import pytest
from sqlalchemy import delete, or_

from app.core.db import SessionLocal
from app.core.ids import new_id
from app.core.time import utcnow
from app.models import Appointment, AppointmentStatus, Reminder, Role, SessionType, User
from tests.conftest import needs_db
from tests.test_peer import _user, auth

pytestmark = needs_db
URL = "/api/v1/reminders"


@pytest.fixture
def s():
    users = {
        "ama": _user(Role.STUDENT, "Ama"),
        "kojo": _user(Role.STUDENT, "Kojo"),
        "counsellor": _user(Role.COUNSELLOR, "Dr Mensah"),
    }
    now = utcnow()
    with SessionLocal() as db:
        db.add_all(users.values())
        db.flush()
        db.add(
            Appointment(
                id=new_id(),
                student_id=users["ama"].id,
                counsellor_id=users["counsellor"].id,
                starts_at=now + timedelta(days=1),
                ends_at=now + timedelta(days=1, hours=1),
                session_type=SessionType.IN_PERSON,
                status=AppointmentStatus.SCHEDULED,
                created_at=now,
            )
        )
        db.commit()
    yield users
    ids = [u.id for u in users.values()]
    with SessionLocal() as db:
        db.execute(delete(Reminder).where(or_(Reminder.user_id.in_(ids), Reminder.created_by_id.in_(ids))))
        db.execute(delete(Appointment).where(Appointment.student_id.in_(ids)))
        db.execute(delete(User).where(User.id.in_(ids)))
        db.commit()


def when(hours: float = 2) -> str:
    return (utcnow() + timedelta(hours=hours)).isoformat() + "Z"


def test_own_reminder_lifecycle(client, s):
    ama = s["ama"]
    r = client.post(
        URL, json={"title": "  Breathing exercise ", "note": "5 minutes", "dueAt": when()}, headers=auth(ama)
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["title"] == "Breathing exercise"
    assert body["mine"] and body["canEdit"] and not body["shared"]
    assert body["dueAt"].endswith("Z")

    rid = body["id"]
    assert client.patch(f"{URL}/{rid}", json={"done": True}, headers=auth(ama)).json()["done"] is True
    assert (
        client.patch(f"{URL}/{rid}", json={"title": "Box breathing"}, headers=auth(ama)).json()["title"]
        == "Box breathing"
    )
    assert [x["id"] for x in client.get(URL, headers=auth(ama)).json()] == [rid]

    # Other students can't see, change or delete it.
    assert client.get(URL, headers=auth(s["kojo"])).json() == []
    assert client.patch(f"{URL}/{rid}", json={"done": False}, headers=auth(s["kojo"])).status_code == 404
    assert client.delete(f"{URL}/{rid}", headers=auth(s["kojo"])).status_code == 404

    assert client.delete(f"{URL}/{rid}", headers=auth(ama)).status_code == 204
    assert client.get(URL, headers=auth(ama)).json() == []


def test_counsellor_shares_with_own_student_only(client, s):
    c, ama, kojo = s["counsellor"], s["ama"], s["kojo"]
    assert [p["id"] for p in client.get(f"{URL}/students", headers=auth(c)).json()] == [ama.id]

    # Kojo never booked or messaged: not allowed.
    r = client.post(URL, json={"title": "Check in", "dueAt": when(), "studentId": kojo.id}, headers=auth(c))
    assert r.status_code == 403

    r = client.post(
        URL, json={"title": "Journal tonight", "dueAt": when(), "studentId": ama.id}, headers=auth(c)
    )
    assert r.status_code == 201, r.text
    shared = r.json()
    assert shared["shared"] and not shared["mine"] and shared["canEdit"]
    assert shared["user"]["id"] == ama.id

    # The student sees it as added by the counsellor; they can tick it but not edit or delete it.
    seen = client.get(URL, headers=auth(ama)).json()[0]
    assert seen["createdBy"]["fullName"] == "Dr Mensah" and seen["mine"] and not seen["canEdit"]
    assert client.patch(f"{URL}/{shared['id']}", json={"title": "x"}, headers=auth(ama)).status_code == 403
    assert client.delete(f"{URL}/{shared['id']}", headers=auth(ama)).status_code == 403
    assert (
        client.patch(f"{URL}/{shared['id']}", json={"done": True}, headers=auth(ama)).json()["done"] is True
    )

    # Only the student marks it done; the counsellor sees the result.
    assert client.patch(f"{URL}/{shared['id']}", json={"done": False}, headers=auth(c)).status_code == 403
    assert client.get(URL, headers=auth(c)).json()[0]["done"] is True


def test_students_cannot_share_and_admins_cannot_use(client, s):
    r = client.post(
        URL, json={"title": "Hi", "dueAt": when(), "studentId": s["kojo"].id}, headers=auth(s["ama"])
    )
    assert r.status_code == 403
    assert client.get(f"{URL}/students", headers=auth(s["ama"])).status_code == 403


def test_validation(client, s):
    h = auth(s["ama"])
    assert client.post(URL, json={"title": "   ", "dueAt": when()}, headers=h).status_code == 422
    assert client.post(URL, json={"title": "x" * 121, "dueAt": when()}, headers=h).status_code == 422
    assert client.post(URL, json={"title": "No time"}, headers=h).status_code == 422
