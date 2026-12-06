"""Start-up check, run before migrations: explain missing settings in plain words instead of crashing
with a long traceback. Exits with code 1 if the API can't start."""

import os
import sys

problems: list[str] = []
production = os.getenv("ENVIRONMENT", "development").lower() == "production" or bool(
    os.getenv("RAILWAY_ENVIRONMENT")
)

db = os.getenv("DATABASE_URL", "")
if not db:
    problems.append(
        "DATABASE_URL is not set. On Railway: add a PostgreSQL database to the project, then in this "
        "service's Variables set DATABASE_URL = ${{Postgres.DATABASE_URL}}"
    )
elif production and ("localhost" in db or "127.0.0.1" in db):
    problems.append(
        "DATABASE_URL points at localhost, which doesn't exist on the server. Use the hosted database's URL."
    )

secret = os.getenv("AUTH_SECRET", "")
if len(secret) < 32:
    problems.append(
        "AUTH_SECRET is missing or shorter than 32 characters. "
        "Set it to the SAME value as the website's AUTH_SECRET."
    )

if problems:
    print("\nEduTherapy API can't start. Fix these variables and redeploy:\n", file=sys.stderr)
    for p in problems:
        print(f"  - {p}", file=sys.stderr)
    print(file=sys.stderr)
    sys.exit(1)
print("Settings OK: database and AUTH_SECRET are set.")
