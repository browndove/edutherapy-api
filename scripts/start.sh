#!/bin/sh
# Start the API: check settings, bring the database up to date, then serve.
# Used by the Dockerfile and by railway.json, so the port is always read correctly from $PORT.
set -e
python -m app.preflight
alembic upgrade head
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips='*'
