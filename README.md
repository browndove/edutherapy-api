# EduTherapy API

FastAPI backend for EduTherapy, the ATU Counselling Unit app. It owns the PostgreSQL database
(tables are created and changed through Alembic migrations) and shares its login with the website
([edutherapy](https://github.com/browndove/edutherapy)), so a user who logs in on the website is
already logged in here.

**Stack:** FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL (psycopg 3) · Pydantic 2 · PyJWT · pytest · Ruff

## Run it

You need Python 3.11+ and PostgreSQL 16. Locally, the easiest database is Docker:

```bash
docker run -d --name edutherapy-db -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=edutherapy \
  -p 5433:5432 postgres:16
```

Then:

```bash
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                 # set AUTH_SECRET (same value as the website's .env)
alembic upgrade head                 # creates every table on a new database
uvicorn app.main:app --reload --port 8000
```

- API docs (try every endpoint): http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/api/v1/health

For demo users, run `npm run db:seed` in the website project after `alembic upgrade head`.

## Deploy (Railway)

The repo has a `Dockerfile` and `railway.json`, so Railway builds the container directly. On start,
`scripts/start.sh` checks the settings, runs `alembic upgrade head` (creates or updates the tables),
then serves on Railway's `$PORT`. `railway.json` sets this start command, so a Custom Start Command
typed in the Railway dashboard is ignored (leave that box empty).
Railway checks `/api/v1/health` before switching traffic to a new deployment.

1. In the Railway project, add a **PostgreSQL** database (**+ New → Database → PostgreSQL**).
2. In this service's **Variables**, set:

   | Variable | Value |
   | --- | --- |
   | `DATABASE_URL` | `${{Postgres.DATABASE_URL}}` (a reference to the database above) |
   | `AUTH_SECRET` | the same value as the website's `AUTH_SECRET` (32+ random characters) |
   | `ALLOWED_ORIGINS` | the website's address, e.g. `https://edutherapy.vercel.app` |
   | `ENVIRONMENT` | `production` (hides `/docs`) |

3. **Settings → Networking → Generate Domain** to get the API's public address. Put it in the
   website's `API_URL` (`https://...`) and `NEXT_PUBLIC_API_WS_URL` (`wss://...`).

For demo users on the new database, run `npm run db:seed` from the website project once, with its
`DATABASE_URL` pointing at Railway's database (use the **public** connection string).

## Tests and lint

```bash
pytest                 # database tests skip themselves if Postgres isn't running
ruff check . && ruff format .
```

`tests/test_migrations.py` fails if the models and the database disagree, or the database is
behind the latest migration.

## The database

This service owns the schema. All table changes go through Alembic:

1. Change or add a model in `app/models/`.
2. `alembic revision --autogenerate -m "add reminder settings"`, then read the generated file in
   `migrations/versions/` and fix anything it got wrong.
3. `alembic upgrade head`.
4. In the website project, run `npm run db:pull` so its Prisma client sees the change.

Notes:

- `0001_baseline` is the schema as it was when this service took ownership (19 tables, 6 enums).
  On a **new** database `alembic upgrade head` creates it. An **existing** database that already
  has these tables only needs `alembic stamp 0001`, once.
- Alembic keeps its version table in a separate `alembic` schema, so Prisma never sees it.
- Autogenerate only compares tables that have a model here. Tables the website still manages
  directly (bookings, community, resources and so on) are left alone until their area moves to
  the API and gets a model.
- Models keep the database's names (`"User"`, `"fullName"`, `timestamp(3)`), mapped to
  snake_case attributes (`full_name`).

## Endpoints

| Method | Path | Who | What |
| --- | --- | --- | --- |
| GET | `/api/v1/health` | anyone | API and database are up |
| GET | `/api/v1/me` | logged in | The current user |
| GET | `/api/v1/counsellors` | logged in | Active counsellors with profiles |
| GET | `/api/v1/conversations` | student, counsellor | Inbox: other person, last message, unread count |
| POST | `/api/v1/conversations` | student, counsellor | Open a conversation (`counsellorId`, or `studentId` for counsellors with a booking) |
| GET | `/api/v1/conversations/{id}` | participants | Latest 300 messages, unread marker, next booked session |
| POST | `/api/v1/conversations/{id}/messages` | participants | Send (1 to 2000 characters, 30 per minute) |
| POST | `/api/v1/conversations/{id}/read` | participants | Mark the other person's messages read |
| GET | `/api/v1/messages/unread-count` | logged in | Unread messages (bell and badges) |
| POST | `/api/v1/ws-ticket` | student, counsellor | 60-second ticket for the WebSocket |
| WS | `/api/v1/ws?ticket=...` | ticket holder | Live `message` and `read` events |

## How login works

The website signs an HS256 token (`userId`, `role`, `name`, `iat`, `exp`) with `AUTH_SECRET` and
stores it in the `et_session` cookie. `app/api/deps.py` accepts that token from the cookie or from
an `Authorization: Bearer` header, and applies the website's rules: deactivated accounts and logins
made before a password change are rejected. The website calls the API from its server, forwarding
the token; browsers only connect directly for the live-updates WebSocket.

Protect a route:

```python
from app.api.deps import CurrentUser, require_roles
from app.models import Role


@router.get("/something")
def something(user: CurrentUser): ...


@router.get("/admin-only", dependencies=[Depends(require_roles(Role.ADMIN))])
def admin_only(): ...
```

## Layout

```
app/
  main.py               App factory: CORS, routers, start-up checks
  core/config.py        Settings from environment / .env
  core/db.py            Engine, sessions, get_db dependency
  core/security.py      Website-compatible tokens, WebSocket tickets, bcrypt check
  core/realtime.py      Open WebSockets per user (live delivery)
  core/ids.py, time.py  Prisma-style ids, UTC timestamps
  models/               SQLAlchemy models, exact copies of the tables
  schemas/              JSON in/out (camelCase, like the website)
  services/             Business rules and database work
  api/deps.py           Current user and role checks
  api/v1/endpoints/     One file per area (health, me, counsellors, messages)
migrations/             Alembic: env.py, versions/, sql/0001_baseline.sql
tests/                  pytest suite
```

## Note for Intel Macs

bcrypt 5.1 has no prebuilt package for Intel Macs, so `requirements.txt` pins `bcrypt<5.1`.
