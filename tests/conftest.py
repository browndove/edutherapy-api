import os

# Tests sign their own tokens; give them a secret before the app reads settings.
os.environ.setdefault("AUTH_SECRET", "test-secret-" + "x" * 40)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.db import engine
from app.main import app

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1", "db", "postgres"}


def _db_available() -> bool:
    # Tests create and delete users, so never run them against a hosted database (e.g. Neon).
    if engine.url.host not in LOCAL_HOSTS and os.environ.get("ALLOW_REMOTE_TEST_DB") != "1":
        return False
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


DB_UP = _db_available()
needs_db = pytest.mark.skipif(
    not DB_UP, reason="Needs a local Postgres (start the edutherapy-db container and set DATABASE_URL to it)"
)


@pytest.fixture
def client() -> TestClient:
    with TestClient(app) as c:
        yield c
