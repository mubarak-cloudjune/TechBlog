# Tech Blog

A full-stack technical publication: a FastAPI + PostgreSQL API and a React +
TypeScript reading room, in one repository.

- Long-form articles with structured sections, categories, tags and full-text search
- Cookie-based authentication with CSRF protection, email verification and password reset
- A persistent reader experience: bookmarks, likes, reading history and progress,
  topic interests, author following and a dashboard
- Public newsletter subscriptions and an editorial contact form, both persisted
- Swagger UI, ReDoc and an OpenAPI schema for the whole API

## Repository layout

```
tech-blog/
├── backend/                  # FastAPI application
│   ├── app/                  # api, core, database, models, repositories, schemas, services
│   ├── migrations/           # Alembic revisions (single linear history)
│   ├── tests/                # pytest suite (isolated SQLite database + temp mailbox)
│   ├── alembic.ini
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── frontend/                 # React + TypeScript + Vite client
│   ├── src/                  # pages, components, hooks, services, store, types
│   ├── package.json / package-lock.json
│   ├── vite.config.ts
│   ├── Dockerfile
│   ├── nginx.conf
│   └── .env.example
├── docker-compose.yml        # PostgreSQL + API + web client
├── .env.example              # environment template for Compose
└── README.md
```

## Quick start with Docker

```bash
cp .env.example .env
# edit SECRET_KEY (and the database password) in .env
docker compose up --build
```

| Service | URL |
|---|---|
| Web client | http://localhost:5173 |
| API | http://localhost:8000 |
| Swagger UI | http://localhost:8000/docs |
| ReDoc | http://localhost:8000/redoc |
| OpenAPI JSON | http://localhost:8000/openapi.json |
| PostgreSQL | localhost:5432 |

The API container runs `alembic upgrade head` before it starts. Compose is
configured for **development**: `ENVIRONMENT=development` and cookies are sent
without `Secure` because the client runs on plain HTTP. For production, run the
images behind TLS and set `ENVIRONMENT=production`; the application then forces
`Secure` cookies and only trusts `FRONTEND_URL`.

## Manual setup

Prerequisites: Python 3.11+ (developed on 3.14), Node.js 20+, PostgreSQL 15+.

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env        # set DATABASE_URL and SECRET_KEY
createdb tech_blog          # or: psql -c "CREATE DATABASE tech_blog"
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Health probes: `GET /health` (liveness) and `GET /health/ready` (database
reachability).

### Frontend

```bash
cd frontend
cp .env.example .env.local  # defaults already target the local API
npm ci
npm run dev -- --host 127.0.0.1 --port 5173
```

Production build: `npm run build` (TypeScript project build + Vite), preview with
`npm run preview`.

## Configuration

Every backend setting has an environment-variable equivalent documented in
[`backend/.env.example`](backend/.env.example). The important ones:

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | SQLAlchemy URL, e.g. `postgresql+psycopg://user:pw@host:5432/tech_blog` |
| `SECRET_KEY` | JWT signing key (required, never commit it) |
| `ENVIRONMENT` | `development` / `test` / `staging` / `production` |
| `FRONTEND_URL` | The one credentialed browser origin trusted by CORS and CSRF |
| `EXTRA_CORS_ORIGINS` | Optional JSON array of additional trusted origins |
| `ACCESS_TOKEN_EXPIRE_MINUTES` / `REFRESH_TOKEN_EXPIRE_DAYS` | Session lifetimes |
| `COOKIE_SECURE` / `COOKIE_SAMESITE` / `COOKIE_DOMAIN` | Cookie attributes |
| `EMAIL_BACKEND` | `file` (development outbox) or `null` |
| `DEV_MAIL_DIR` | Where the development email adapter writes `outbox.jsonl` |
| `EMAIL_FROM` / `CONTACT_INBOX` | Notification branding and editorial inbox |
| `EXPOSE_DEV_CODES` | Returns one-time codes in API responses in non-production |
| `RATE_LIMIT_*` | In-process limits for signup, signin, reset and OTP |

Frontend (`frontend/.env.local`):

| Variable | Purpose |
|---|---|
| `VITE_DATA_MODE` | `api` (default here) or `mock` |
| `VITE_AUTH_MODE` | `api` for the HttpOnly-cookie session flow |
| `VITE_API_BASE_URL` | Must include `/api/v1`; e.g. `http://127.0.0.1:8000/api/v1` |

The API trusts `http://localhost:5173` and `http://127.0.0.1:5173` in
development. Any other origin must be set as `FRONTEND_URL` (and must match the
browser's `Origin` exactly, scheme and port included).

## Tests

Backend (uses a temporary SQLite database and a temporary mailbox; it never
touches the development database):

```bash
cd backend
.venv/bin/pytest -q
```

Frontend static checks:

```bash
cd frontend
npx tsc --noEmit
npx vite build
```

## Migrations

```bash
cd backend
alembic upgrade head            # apply
alembic current                 # show the active revision
alembic downgrade -1            # roll back one revision
alembic check                   # models vs. migrations drift
```

The migration chain is linear and additive for existing installs: Phase 3
created content tables, Phase 4 added reader interactions, and Phase 6 added
`newsletter_subscriptions` and `contact_messages`. No migration drops or rewrites
user, article or interaction data. The development database is upgraded in place.

## API overview

- `/api/v1/auth/*` — CSRF bootstrap, signup, signin, refresh, logout, email
  verification, password reset
- `/api/v1/users/me*` — profile, sessions, bookmarks, likes, reading history,
  topics, followed authors, dashboard
- `/api/v1/articles*` — paginated discovery, search, featured, trending,
  author/category filters, detail, publishing workflow
- `/api/v1/authors`, `/api/v1/categories`, `/api/v1/tags`, `/api/v1/topics`
- `/api/v1/newsletter/subscribe`, `/api/v1/newsletter/unsubscribe`, `/api/v1/contact`

Authentication uses HttpOnly `aether_access_token` / `aether_refresh_token`
cookies (legacy names retained for session compatibility) plus a readable
`aether_csrf_token` echoed in `X-CSRF-Token` on unsafe requests. Bearer tokens
remain accepted for scripts and Swagger's *Authorize* dialog.

## Known limitations

- Recommendations are scored client-side from real published articles; there is
  no ranking service yet.
- Email uses the file adapter (`.devmail/outbox.jsonl`). A production SMTP or
  provider adapter implements the same `EmailSender` interface.
- The frontend has no unit-test runner; its behaviour is covered by TypeScript,
  the production build and repeated browser end-to-end journeys.
- Rate limiting is in-process, so it is per API instance.
