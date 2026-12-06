"""Student-to-student chats: approval, privacy of requests, declines and blocking."""

import pytest
from sqlalchemy import delete, or_

from app.core.db import SessionLocal
from app.core.ids import new_id
from app.core.security import create_token
from app.core.time import utcnow
from app.models import Block, PeerConversation, PeerMessage, Role, User
from tests.conftest import needs_db

pytestmark = needs_db
GENERIC = "If a student with those details uses EduTherapy"


def _user(role: Role, name: str, activated: bool = True) -> User:
    now = utcnow()
    return User(
        id=f"test_{new_id()}",
        email=f"{new_id()}@test.local",
        password_hash="x" if activated else "",
        full_name=name,
        role=role,
        student_number=f"T{new_id()[-8:].upper()}",
        is_active=True,
        must_change_password=False,
        created_at=now,
        updated_at=now,
    )


@pytest.fixture
def s():
    users = {
        "ama": _user(Role.STUDENT, "Ama"),
        "kojo": _user(Role.STUDENT, "Kojo"),
        "esi": _user(Role.STUDENT, "Esi"),
        "pending": _user(Role.STUDENT, "Not Activated", activated=False),
        "counsellor": _user(Role.COUNSELLOR, "Counsellor"),
    }
    with SessionLocal() as db:
        db.add_all(users.values())
        db.commit()
    yield users
    ids = [u.id for u in users.values()]
    with SessionLocal() as db:
        convos = [
            c.id
            for c in db.query(PeerConversation).filter(
                or_(PeerConversation.user_a_id.in_(ids), PeerConversation.user_b_id.in_(ids))
            )
        ]
        db.execute(delete(PeerMessage).where(PeerMessage.conversation_id.in_(convos)))
        db.execute(delete(PeerConversation).where(PeerConversation.id.in_(convos)))
        db.execute(delete(Block).where(or_(Block.blocker_id.in_(ids), Block.blocked_id.in_(ids))))
        db.execute(delete(User).where(User.id.in_(ids)))
        db.commit()


def auth(u: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_token(u.id, u.role.value, u.full_name)}"}


def ask(client, sender: User, identifier: str, note: str = ""):
    r = client.post(
        "/api/v1/peer/requests", json={"identifier": identifier, "note": note}, headers=auth(sender)
    )
    assert r.status_code == 202, r.text
    assert r.json()["message"].startswith(GENERIC)
    return r


def inbox(client, u: User) -> dict:
    return client.get("/api/v1/peer/chats", headers=auth(u)).json()


def connect(client, a: User, b: User) -> str:
    ask(client, a, b.email)
    req = inbox(client, b)["requests"][0]
    return client.post(f"/api/v1/peer/requests/{req['id']}/accept", headers=auth(b)).json()["id"]


def test_request_by_email_needs_approval_before_messages(client, s):
    ama, kojo = s["ama"], s["kojo"]
    ask(client, ama, kojo.email.upper(), note="Hi, it's Ama from Level 300")
    reqs = inbox(client, kojo)["requests"]
    assert len(reqs) == 1 and reqs[0]["sender"]["fullName"] == "Ama" and reqs[0]["note"].startswith("Hi")
    assert inbox(client, ama) == {"chats": [], "requests": []}  # the sender sees nothing until accepted
    chat_id = reqs[0]["id"]
    assert (
        client.post(
            f"/api/v1/peer/chats/{chat_id}/messages", json={"body": "hey"}, headers=auth(ama)
        ).status_code
        == 404
    )

    assert client.post(f"/api/v1/peer/requests/{chat_id}/accept", headers=auth(kojo)).status_code == 200
    r = client.post(
        f"/api/v1/peer/chats/{chat_id}/messages", json={"body": "Thanks for accepting"}, headers=auth(ama)
    )
    assert r.status_code == 201
    assert client.get("/api/v1/messages/unread-count", headers=auth(kojo)).json()["count"] == 1
    detail = client.get(f"/api/v1/peer/chats/{chat_id}", headers=auth(kojo)).json()
    assert (
        detail["other"]["fullName"] == "Ama"
        and detail["other"]["subtitle"] == "Student"
        and detail["canMessage"]
    )
    assert client.post(f"/api/v1/peer/chats/{chat_id}/read", headers=auth(kojo)).status_code == 204
    assert client.get("/api/v1/messages/unread-count", headers=auth(kojo)).json()["count"] == 0


def test_request_by_student_id(client, s):
    ask(client, s["ama"], s["esi"].student_number.lower())
    assert len(inbox(client, s["esi"])["requests"]) == 1


def test_unknown_self_unactivated_and_staff_get_the_same_answer_and_nothing_happens(client, s):
    ama = s["ama"]
    for ident in ["nobody@nowhere.test", ama.email, s["pending"].email, s["counsellor"].email]:
        ask(client, ama, ident)
    with SessionLocal() as db:
        assert not db.query(PeerConversation).filter(PeerConversation.requested_by_id == ama.id).count()


def test_counsellors_cannot_use_student_chats(client, s):
    assert client.get("/api/v1/peer/chats", headers=auth(s["counsellor"])).status_code == 403


def test_declined_request_cannot_be_resent(client, s):
    ama, kojo = s["ama"], s["kojo"]
    ask(client, ama, kojo.email)
    req = inbox(client, kojo)["requests"][0]
    assert client.post(f"/api/v1/peer/requests/{req['id']}/decline", headers=auth(kojo)).status_code == 204
    ask(client, ama, kojo.email)  # looks the same to Ama...
    assert inbox(client, kojo)["requests"] == []  # ...but Kojo isn't asked again
    # Kojo can still change his mind and ask Ama himself.
    ask(client, kojo, ama.email)
    assert len(inbox(client, ama)["requests"]) == 1


def test_asking_back_accepts(client, s):
    ama, esi = s["ama"], s["esi"]
    ask(client, ama, esi.email)
    ask(client, esi, ama.email)
    assert len(inbox(client, ama)["chats"]) == 1 and len(inbox(client, esi)["chats"]) == 1


def test_blocking_stops_messages_and_requests_both_ways(client, s):
    ama, kojo = s["ama"], s["kojo"]
    chat_id = connect(client, ama, kojo)
    assert client.post(f"/api/v1/peer/blocks/{ama.id}", headers=auth(kojo)).status_code == 204

    r = client.post(f"/api/v1/peer/chats/{chat_id}/messages", json={"body": "hello?"}, headers=auth(ama))
    assert r.status_code == 403 and r.json()["detail"] == "You can't message this person."
    r = client.post(f"/api/v1/peer/chats/{chat_id}/messages", json={"body": "hi"}, headers=auth(kojo))
    assert r.status_code == 403
    me = client.get(f"/api/v1/peer/chats/{chat_id}", headers=auth(kojo)).json()
    assert me["blockedByMe"] and not me["canMessage"]
    them = client.get(f"/api/v1/peer/chats/{chat_id}", headers=auth(ama)).json()
    assert not them["blockedByMe"] and not them["canMessage"]  # Ama isn't told she was blocked

    assert client.delete(f"/api/v1/peer/blocks/{ama.id}", headers=auth(kojo)).status_code == 204
    r = client.post(f"/api/v1/peer/chats/{chat_id}/messages", json={"body": "back again"}, headers=auth(ama))
    assert r.status_code == 201


def test_blocking_declines_a_waiting_request_and_silences_new_ones(client, s):
    ama, esi = s["ama"], s["esi"]
    ask(client, ama, esi.email)
    assert client.post(f"/api/v1/peer/blocks/{ama.id}", headers=auth(esi)).status_code == 204
    assert inbox(client, esi)["requests"] == []
    ask(client, ama, esi.email)
    assert inbox(client, esi)["requests"] == []


def test_outsiders_cannot_open_a_chat(client, s):
    chat_id = connect(client, s["ama"], s["kojo"])
    assert client.get(f"/api/v1/peer/chats/{chat_id}", headers=auth(s["esi"])).status_code == 404


def test_request_arrives_live(client, s):
    ama, kojo = s["ama"], s["kojo"]
    ticket = client.post("/api/v1/ws-ticket", headers=auth(kojo)).json()["ticket"]
    with client.websocket_connect(f"/api/v1/ws?ticket={ticket}") as ws:
        ask(client, ama, kojo.email)
        assert ws.receive_json()["type"] == "request"


def search(client, me: User, q: str) -> list[dict]:
    r = client.get("/api/v1/peer/students", params={"q": q}, headers=auth(me))
    assert r.status_code == 200, r.text
    return r.json()


def test_name_search_shows_names_only_and_hides_the_right_people(client, s):
    ama = s["ama"]
    names = [m["fullName"] for m in search(client, ama, "o")]  # too short: nothing
    assert names == []
    found = search(client, ama, "koj")
    assert [m["fullName"] for m in found] == ["Kojo"]
    assert set(found[0]) == {"id", "fullName", "state", "chatId"}  # no email or student ID
    assert search(client, ama, "ama") == []  # never yourself
    assert search(client, ama, "not activ") == []  # accounts that can't log in yet
    assert search(client, ama, "counsellor") == []  # students only
    assert search(client, ama, "%") == [] and search(client, ama, "__") == []  # wildcards are literal


def test_search_hides_blocks_both_ways(client, s):
    ama, kojo = s["ama"], s["kojo"]
    client.post(f"/api/v1/peer/blocks/{ama.id}", headers=auth(kojo))
    assert search(client, ama, "kojo") == []
    assert search(client, kojo, "ama") == []


def test_request_from_search_and_states(client, s):
    ama, kojo, esi = s["ama"], s["kojo"], s["esi"]
    r = client.post("/api/v1/peer/requests", json={"userId": kojo.id}, headers=auth(ama))
    assert r.status_code == 202 and r.json()["message"].startswith(GENERIC)
    assert search(client, ama, "kojo")[0]["state"] == "requested"
    assert search(client, kojo, "ama")[0]["state"] == "incoming"

    req = inbox(client, kojo)["requests"][0]
    client.post(f"/api/v1/peer/requests/{req['id']}/decline", headers=auth(kojo))
    assert search(client, ama, "kojo")[0]["state"] == "requested"  # the decline stays private
    assert search(client, kojo, "ama")[0]["state"] == "none"  # Kojo may still ask Ama himself

    chat_id = connect(client, ama, esi)
    match = search(client, ama, "esi")[0]
    assert match["state"] == "chatting" and match["chatId"] == chat_id


def test_request_needs_a_target(client, s):
    r = client.post("/api/v1/peer/requests", json={"note": "hi"}, headers=auth(s["ama"]))
    assert r.status_code == 422


def test_blocking_hides_online_status(client, s):
    ama, kojo = s["ama"], s["kojo"]
    chat_id = connect(client, ama, kojo)
    ticket = client.post("/api/v1/ws-ticket", headers=auth(kojo)).json()["ticket"]
    with client.websocket_connect(f"/api/v1/ws?ticket={ticket}"):
        assert (
            client.get(f"/api/v1/peer/chats/{chat_id}", headers=auth(ama)).json()["presence"]["online"]
            is True
        )
        client.post(f"/api/v1/peer/blocks/{ama.id}", headers=auth(kojo))
        assert (
            client.get(f"/api/v1/peer/chats/{chat_id}", headers=auth(ama)).json()["presence"]["online"]
            is False
        )
