# EduTherapy API (FastAPI)

Python backend for EduTherapy. It shares the website's PostgreSQL database and login, so a user
who logs in on the website is already logged in here.

**Stack:** FastAPI · SQLAlchemy 2 · psycopg 3 · Pydantic 2 · PyJWT · pytest · Ruff

## Run it

You need Python 3.11+ and the database the Next.js app uses (the `edutherapy-db` Docker container
on port 5433).

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                 # then paste AUTH_SECRET from ../.env
uvicorn app.main:app --reload --port 8000
```

- API docs (try every endpoint): http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/api/v1/health

To call protected endpoints from /docs, click **Authorize** and paste a login token. The website's
`et_session` cookie value works, because both sides use the same `AUTH_SECRET`.

## Tests and lint

```bash
pytest                 # API tests skip themselves if the database isn't running
ruff check . && ruff format .
```

## Endpoints so far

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

The website calls these from the server with `src/lib/api.ts`, which forwards the login cookie.
The browser only talks to the API for the live-updates WebSocket (`src/components/chat/LiveUpdates.tsx`).

## How login works

The website signs an HS256 token (`userId`, `role`, `name`, `iat`, `exp`) with `AUTH_SECRET` and
stores it in the `et_session` cookie (`src/lib/token.ts`). `app/api/deps.py` accepts that token from
the cookie or from an `Authorization: Bearer` header, and applies the website's rules:
deactivated accounts and logins made before a password change are rejected.

Protect a route:

```python
from app.api.deps import CurrentUser, require_roles
from app.models import Role


@router.get("/something")
def something(user: CurrentUser): ...


@router.get("/admin-only", dependencies=[Depends(require_roles(Role.ADMIN))])
def admin_only(): ...
```

## Database

Prisma (`../prisma/schema.prisma`) owns the table structure for now. To change a table, edit the
Prisma schema, run `npm run db:push` in the website folder, then update the matching class in
`app/models/`. The Python models keep Prisma's names (`"User"`, `"fullName"`) and map them to
snake_case attributes (`full_name`).

## Layout

```
backend/
  app/
    main.py               App factory: CORS, routers, start-up checks
    core/config.py        Settings from environment / .env
    core/db.py            Engine, sessions, get_db dependency
    core/security.py      Website-compatible tokens, bcrypt password check
    models/               SQLAlchemy models mirroring the Prisma tables
    schemas/              JSON in/out (camelCase, like the website)
    api/deps.py           Current user and role checks
    api/v1/router.py      Collects the endpoint routers under /api/v1
    api/v1/endpoints/     One file per area (health, me, counsellors, ...)
  tests/                  pytest suite
  requirements.txt        Runtime dependencies
  requirements-dev.txt    + test and lint tools
```

## Note for Intel Macs

bcrypt 5.1 has no prebuilt package for Intel Macs, so `requirements.txt` pins `bcrypt<5.1`
(5.0 installs without needing a Rust compiler).
