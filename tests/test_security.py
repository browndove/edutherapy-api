import jwt

from app.core.config import Settings, get_settings
from app.core.security import create_token, decode_token, verify_password


def test_token_round_trip_uses_website_claims():
    token = create_token("user_1", "STUDENT", "Ama")
    payload = jwt.decode(token, get_settings().auth_secret, algorithms=["HS256"])
    assert payload["userId"] == "user_1" and payload["role"] == "STUDENT" and payload["name"] == "Ama"
    data = decode_token(token)
    assert data is not None and data.user_id == "user_1" and data.issued_at is not None


def test_forged_and_garbage_tokens_are_rejected():
    forged = jwt.encode({"userId": "u", "role": "ADMIN"}, "some-other-secret-" + "y" * 30, algorithm="HS256")
    assert decode_token(forged) is None
    assert decode_token("not-a-token") is None


def test_token_without_user_id_is_rejected():
    token = jwt.encode({"role": "STUDENT"}, get_settings().auth_secret, algorithm="HS256")
    assert decode_token(token) is None


def test_bcryptjs_hash_is_accepted():
    # A $2a$ hash of "Password123!" in the format bcryptjs produces.
    import bcrypt

    hashed = bcrypt.hashpw(b"Password123!", bcrypt.gensalt(prefix=b"2a")).decode()
    assert verify_password("Password123!", hashed)
    assert not verify_password("wrong", hashed)
    assert not verify_password("x", "")


def test_database_url_accepts_prisma_style_url():
    s = Settings(database_url="postgresql://u:p@h:5432/db", auth_secret="x" * 32)
    assert s.database_url == "postgresql+psycopg://u:p@h:5432/db"
