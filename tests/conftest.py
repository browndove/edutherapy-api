import os

# Tests sign their own tokens; give them a secret before the app reads settings.
os.environ.setdefault("AUTH_SECRET", "test-secret-" + "x" * 40)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.db import engine
from app.main import app


def _db_available() -> bool:
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


DB_UP = _db_available()
needs_db = pytest.mark.skipif(not DB_UP, reason="Postgres is not running (start the edutherapy-db container)")


@pytest.fixture
def client() -> TestClient:
    with TestClient(app) as c:
        yield c
