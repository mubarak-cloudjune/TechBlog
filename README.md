# TechBlog

**A full-stack AI-assisted technology publication.** TechBlog pairs a FastAPI +
PostgreSQL API with a React + TypeScript reading room, an authoring studio, a
deterministic recommendation engine and a permission-gated editorial console.
Gemini is used server-side to suggest article metadata; it never sees a browser
and never publishes on its own.

- Repository: <https://github.com/mubarak-cloudjune/TechBlog>
- Default branch: `main`
- License: not declared in this repository (add one before redistribution)

---

## A. Introduction

TechBlog is a production-shaped blogging platform built as a single repository
with two deployable services:

1. **`backend/`** — a FastAPI application using SQLAlchemy 2, Alembic and
   Pydantic v2, backed by PostgreSQL. It owns authentication, content,
   interactions, recommendations, AI metadata and administration.
2. **`frontend/`** — a React 18 + TypeScript single-page app built with Vite,
   styled with Tailwind CSS and wired with React Router, TanStack Query, Zustand
   and Axios.

The project is organised in strict layers (router → service → repository →
model) so that HTTP concerns, business rules and persistence stay separate. The
result is a codebase you can read top-down: every endpoint has a matching
service, and every service has a matching repository.

---

## B. Features

### Reader experience
- Long-form articles with structured sections, optional code blocks and callouts
- Full-text search, category/tag/author filters, featured and trending feeds
- Persistent bookmarks, likes, reading history and reading progress
- Topic interests, author following and a personal dashboard
- Server-generated recommendation feed with human-readable reasons
- Newsletter subscription and an editorial contact form, both persisted

### Authoring studio
- Create, edit, submit and publish articles from `/studio`
- Owner-scoped visibility: authors see their own rows, editors see the workspace
- Draft/id-based editing, status filters and a review queue
- Idempotent author-profile linking (`POST /authors/me`)
- Gemini metadata assistant for title, subtitle, excerpt, SEO description, tags,
  category and reading time — suggestions only, never auto-saved

### Editorial administration
- `/admin` console for editors and administrators (read-only overview by default)
- Publication health: account counts by role, article counts by status, taxonomy
  totals and the in-review queue
- Paginated, sanitised account directory (never a password hash or token)
- Category and tag management through the existing role-checked endpoints
- No public admin registration; administrators are created with a CLI

### Platform
- Cookie-based sessions with CSRF protection and refresh-token rotation
- Argon2 password hashing, email verification and password-reset OTPs
- Deterministic, explainable recommendations (no embeddings or opaque model)
- Swagger UI, ReDoc and an OpenAPI schema for the whole API
- GitHub Actions CI for backend tests and frontend type/lint/build checks

---

## C. Technology Stack

| Layer | Technology |
|---|---|
| Frontend framework | React 18, TypeScript 5 |
| Build tool | Vite 6 |
| Styling | Tailwind CSS 3 |
| Routing | React Router 6 |
| Server state | TanStack Query 5 |
| Client state | Zustand 5 |
| HTTP | Axios 1 |
| Forms / validation | React Hook Form, Zod |
| Icons | lucide-react |
| Backend framework | FastAPI, Pydantic v2 |
| ORM / migrations | SQLAlchemy 2, Alembic |
| Database driver | Psycopg 3 (PostgreSQL); SQLite only for tests |
| Auth | JWT (HS256), Argon2, HttpOnly cookies, CSRF double-submit |
| AI provider | Google Gemini (server-side, optional) |
| Backend tests | pytest |
| Containerisation | Docker, Docker Compose, nginx |
| CI | GitHub Actions |

> No vector database, embeddings, message queue, RAG pipeline or autonomous
> agent is used. Recommendations are deterministic rules over existing tables.

---

## D. Architecture

```mermaid
flowchart TD
    subgraph Browser["Browser (React SPA)"]
        Pages["Pages / Components"]
        Hooks["TanStack Query hooks"]
        Store["Zustand store"]
        Pages --> Hooks
        Pages --> Store
    end

    subgraph API["FastAPI"]
        Routers["API routers<br/>app/api/v1/endpoints"]
        Deps["Dependencies<br/>auth + service providers"]
        Services["Services<br/>business rules + authorization"]
        Repos["Repositories<br/>SQLAlchemy queries"]
        Models["Models<br/>SQLAlchemy entities"]
        Schemas["Pydantic schemas<br/>camelCase contracts"]
        Routers --> Deps
        Routers --> Schemas
        Routers --> Services
        Services --> Repos
        Repos --> Models
    end

    DB[("PostgreSQL")]
    Gemini["Google Gemini API"]

    Hooks -->|"Axios + cookies + CSRF"| Routers
    Models --> DB
    Services -->|"server-side key only"| Gemini
```

**Rules enforced by the code**

- Routers parse HTTP input, declare contracts and delegate.
- Services own business rules, authorization and transactions.
- Repositories query and flush; they never commit or authorise.
- Responses are camelCase (`CamelModel`), Python stays snake_case.
- The browser never receives a Gemini key, database credential or password hash.

---

## E. Repository Structure

```
TechBlog/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── dependencies.py          # auth + service providers
│   │   │   └── v1/
│   │   │       ├── router.py            # mounts every v1 router
│   │   │       └── endpoints/           # articles, authors, studio, admin, ai, ...
│   │   ├── core/                        # config, security, permissions, rate limits
│   │   ├── database/                    # engine, session, declarative base
│   │   ├── models/                      # SQLAlchemy entities
│   │   ├── repositories/                # query layer
│   │   ├── schemas/                     # Pydantic request/response models
│   │   ├── services/                    # business logic + orchestration
│   │   ├── cli/                         # operator commands (admin bootstrap)
│   │   └── main.py                      # app factory, CORS, OpenAPI metadata
│   ├── migrations/                      # Alembic revisions (linear chain)
│   ├── scripts/seed.py                  # idempotent demo catalogue seed
│   ├── tests/                           # pytest suite (SQLite + temp mailbox)
│   ├── alembic.ini
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── pages/                       # route-level screens (incl. Studio, Admin)
│   │   ├── components/                  # reusable UI
│   │   ├── hooks/                       # TanStack Query wrappers
│   │   ├── services/                    # Axios clients + mock data
│   │   ├── store/                       # Zustand app/reader state
│   │   ├── routes/AppRouter.tsx         # route map
│   │   └── types/                       # shared TypeScript contracts
│   ├── vite.config.ts
│   ├── Dockerfile
│   ├── nginx.conf
│   └── .env.example
├── docker-compose.yml                   # PostgreSQL + API + web client
├── .env.example                         # Compose environment template
├── .github/workflows/ci.yml             # backend + frontend CI
├── IMPLEMENTATION_GUIDE.md              # deep implementation notes
├── PROJECT_AUDIT.md                     # preserved baseline audit
└── README.md
```

---

## F. Database Design

PostgreSQL is the runtime database; the test suite runs against a temporary
SQLite file. The schema has **18 tables** (15 entities + 3 association tables)
across five linear Alembic revisions. No migration drops or rewrites existing
user, article or interaction data.

```mermaid
erDiagram
    USERS ||--o| AUTHORS : "owns profile"
    USERS ||--o{ AUTH_SESSIONS : "has"
    USERS ||--o{ BOOKMARKS : "creates"
    USERS ||--o{ LIKES : "creates"
    USERS ||--o{ READING_HISTORY : "reads"
    USERS ||--o{ EMAIL_VERIFICATION_TOKENS : "verifies"
    USERS ||--o{ PASSWORD_RESET_TOKENS : "resets"
    USERS }o--o{ TOPICS : "user_topics"
    USERS }o--o{ AUTHORS : "follows"

    AUTHORS ||--o{ ARTICLES : "writes"
    CATEGORIES ||--o{ ARTICLES : "classifies"
    ARTICLES }o--o{ TAGS : "article_tags"
    ARTICLES ||--o{ LIKES : "receives"
    ARTICLES ||--o{ BOOKMARKS : "receives"
    ARTICLES ||--o{ READING_HISTORY : "tracked in"
```

**Integrity rules**

- `articles.category_id` and `articles.author_id` are `RESTRICT`: content is
  never silently deleted as a side effect.
- `article_tags` cascades on tag deletion; articles are untouched.
- `users.id`, `authors.id`, `articles.id` are UUIDs.
- Article bodies are stored as structured JSON sections, validated by Pydantic.

**Migrations**

```bash
cd backend
alembic upgrade head      # apply
alembic current           # show active revision
alembic downgrade -1      # roll back one revision
alembic check             # detect model/migration drift
```

---

## G. Authentication & Authorization

Sessions are cookie-based and CSRF-protected:

1. `GET /api/v1/auth/csrf` sets the readable `aether_csrf_token` cookie.
2. Signup/signin set HttpOnly `aether_access_token` (15 min) and
   `aether_refresh_token` (7 days) cookies.
3. Unsafe cookie-authenticated requests must echo the CSRF token in
   `X-CSRF-Token`; the `Origin` allow-list is checked as well.
4. Refresh rotates tokens and detects reuse; all sessions can be revoked.
5. Passwords use Argon2. Email verification and password-reset OTPs are
   preserved across the whole flow.
6. Bearer tokens remain accepted for scripts and Swagger; they are exempt from
   CSRF because they are not cookie-authenticated.

**Roles:** `reader`, `author`, `editor`, `admin`.

| Constant | Roles |
|---|---|
| `WRITING_ROLES` | `author`, `editor`, `admin` |
| `EDITORIAL_ROLES` | `editor`, `admin` |

- Article ownership is derived from `article.author.user_id`, never from a
  request field.
- Studio visibility: authors see only their own rows; editors/admins see the
  whole workspace. Someone else's draft is a `404`.
- Frontend roles are never trusted — every studio, AI and admin request is
  re-authorised on the server.

### Admin bootstrap

There is no public admin-registration endpoint. Create or promote an
administrator with the operator CLI:

```powershell
cd backend
.\TechBlog\Scripts\python.exe -m app.cli.bootstrap_admin `
  --email admin@techblog.local --name "Admin"
```

- Refuses `production`; `staging` requires `--allow-staging`.
- Prompts for a password (never echoed, printed or hardcoded).
- Idempotent: re-running promotes the same account without resetting a password.
- Optionally creates/links an author profile (`--no-author-profile` disables it).

---

## H. Article Lifecycle

```mermaid
stateDiagram-v2
    [*] --> draft: create
    draft --> in_review: submit-review
    in_review --> published: publish (editor/admin, or owner)
    draft --> published: publish (owner self-publish)
    published --> archived: archive
    in_review --> archived: archive
    draft --> [*]: delete
```

- Authors create and edit their own articles.
- Authors may publish their own articles in this build; editors/admins may
  publish or archive any article.
- `PATCH /articles/{id}` edits title, body and taxonomy but rejects status
  changes — status transitions go through explicit workflow endpoints.
- Deleting a published or in-review article archives it instead of destroying
  content.

**Studio endpoints**

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/v1/studio/me` | Can the caller write? Is an author profile linked? |
| `GET` | `/api/v1/studio/articles` | My articles (editors: full workspace), filterable by `status` |
| `GET` | `/api/v1/studio/articles/{id}` | Load one article; drafts are owner/editor only |
| `GET` | `/api/v1/articles/mine` | Compatibility view of the caller's articles |
| `POST` | `/api/v1/authors/me` | Idempotently link an author profile to the account |

**Frontend routes**

- `/studio` — list, status filters, publish/submit/delete actions
- `/studio/new` — create draft, save, or save and publish
- `/studio/:id` — load by id (works for drafts)
- `/write`, `/articles/:slug/edit` — legacy aliases kept working

---

## I. AI Features (Gemini)

Gemini generates **metadata suggestions only**. Nothing is persisted or
published by the AI call; the editor applies suggestions and saves through
`PATCH /api/v1/articles/{id}`.

### Configuration (server only)

```dotenv
GEMINI_API_KEY=            # leave empty to disable the endpoint
GEMINI_MODEL=gemini-2.5-flash
GEMINI_API_BASE_URL=https://generativelanguage.googleapis.com/v1beta
GEMINI_TIMEOUT_SECONDS=20
GEMINI_MAX_INPUT_CHARS=20000
GEMINI_MAX_OUTPUT_TOKENS=1024
RATE_LIMIT_AI_METADATA=10
RATE_LIMIT_AI_METADATA_WINDOW_SECONDS=300
```

### Endpoints

| Method | Path | Auth | Notes |
|---|---|---|---|
| `GET` | `/api/v1/ai/status` | public | Reports `configured`, `model`, features; never the key |
| `POST` | `/api/v1/ai/metadata` | author/editor/admin | Returns validated suggestions |

`POST /ai/metadata` request:

```json
{
  "title": "Optional working title",
  "content": "Plain-text draft body, at least 40 characters",
  "category": "artificial-intelligence",
  "tags": ["Inference"]
}
```

Response:

```json
{
  "title": "…",
  "subtitle": "…",
  "excerpt": "…",
  "seoDescription": "…",
  "tags": ["Inference"],
  "category": "artificial-intelligence",
  "readingLevel": "advanced",
  "readingTimeMinutes": 7,
  "model": "gemini-2.5-flash",
  "provider": "gemini"
}
```

### Safety and failure handling

- **Key:** backend only, sent as an `x-goog-api-key` header; never in a query
  string, response or frontend build.
- **Size:** content is capped at 20,000 characters at both schema and service
  level.
- **Timeout:** every provider call honours `GEMINI_TIMEOUT_SECONDS`.
- **Validation:** the model must return a JSON object; fenced code is stripped,
  the shape is validated, and unusable output is rejected.
- **Vocabulary mapping:** suggested tags map onto existing tag rows and unknown
  tags are dropped; category suggestions must match an existing slug.
- **Failure codes:** empty key → `503 AI_NOT_CONFIGURED`; timeout → `502
  AI_TIMEOUT`; unreachable → `502 AI_UNAVAILABLE`; malformed output → `502
  AI_INVALID_JSON`; provider `429` → `429 AI_QUOTA_EXCEEDED` with `Retry-After`.
- **Rate limit:** per-account sliding window (default 10 requests / 5 minutes).
- **Test seam:** `AiMetadataService` accepts any object with
  `generate_json(system_instruction, prompt)`, so tests inject a fake and never
  call Google.

### Recommendations

`GET /api/v1/users/me/recommendations` is deterministic and anonymous-friendly:

| Signal | Effect |
|---|---|
| Category matches a followed topic | `+8` |
| Tag matches a followed topic | `+3` per tag (max 2) |
| Author is followed | `+10` |
| Category affinity from likes/bookmarks/reads | `+4` |
| Tag affinity from likes/bookmarks | `+2` |
| Published in the last 14 days | `+2` |
| Published 15–30 days ago | `+1` |
| Popularity (`views/5000 + likes/50`, capped) | up to `+3` |
| Already read | `−6` |
| Already liked/bookmarked | `+0.5` |

Only published articles are scored; the pool is the newest 400 published rows.
Each item returns `score`, human-readable `reasons` and stable `reasonCodes`.
Guests and accounts with no signals receive a fallback with
`personalized: false`. No embeddings or vector store are involved.

---

## J. API Reference

All routes are served under `/api/v1`. The same routers are also mounted without
the prefix (hidden from the docs) for backwards compatibility. Interactive docs:

- Swagger UI — <http://localhost:8000/docs>
- ReDoc — <http://localhost:8000/redoc>
- OpenAPI JSON — <http://localhost:8000/openapi.json>

| Area | Base path |
|---|---|
| Authentication | `/api/v1/auth/*` |
| Profile, sessions, bookmarks, likes, history | `/api/v1/users/me*` |
| Articles, search, feeds, publishing | `/api/v1/articles*` |
| Authors & following | `/api/v1/authors*` |
| Categories | `/api/v1/categories*` |
| Tags | `/api/v1/tags*` |
| Topics | `/api/v1/topics*` |
| Authoring studio | `/api/v1/studio/*` |
| Recommendations | `/api/v1/users/me/recommendations` |
| AI metadata | `/api/v1/ai/status`, `/api/v1/ai/metadata` |
| Administration | `/api/v1/admin/overview`, `/api/v1/admin/users` |
| Newsletter & contact | `/api/v1/newsletter/*`, `/api/v1/contact` |
| Health | `/health`, `/health/ready` |

The error envelope is stable:

```json
{ "error": { "code": "…", "message": "…", "details": {} }, "message": "…" }
```

---

## K. Setup & Installation

**Prerequisites:** Python 3.13 (developed on it; 3.11+ works), Node.js 20+,
PostgreSQL 15+ (or Docker).

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env                # set DATABASE_URL and SECRET_KEY
createdb tech_blog                  # or: psql -c "CREATE DATABASE tech_blog"
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Frontend

```bash
cd frontend
cp .env.example .env.local          # defaults target the local API
npm ci
npm run dev -- --host 127.0.0.1 --port 5173
```

### Seed content and create an administrator

```bash
cd backend
python -m scripts.seed
python -m app.cli.bootstrap_admin --email admin@techblog.local --name "Admin"
```

---

## L. Environment Variables

Backend (`backend/.env`) — see [`backend/.env.example`](backend/.env.example):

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
| `EXPOSE_DEV_CODES` | Returns one-time codes in non-production responses |
| `RATE_LIMIT_*` | In-process limits for auth, OTP and AI |
| `GEMINI_*` | Gemini key, model, base URL, size/timeout limits (optional) |

Frontend (`frontend/.env.local`):

| Variable | Purpose |
|---|---|
| `VITE_DATA_MODE` | `api` (default) or `mock` |
| `VITE_AUTH_MODE` | `api` for the HttpOnly-cookie session flow |
| `VITE_API_BASE_URL` | Must include `/api/v1`, e.g. `http://127.0.0.1:8000/api/v1` |

The API trusts `http://localhost:5173` and `http://127.0.0.1:5173` in
development. Any other origin must be set as `FRONTEND_URL` and match the
browser's `Origin` exactly (scheme and port included).

---

## M. Running Locally

| Service | URL |
|---|---|
| Web client | <http://localhost:5173> |
| API | <http://localhost:8000> |
| Swagger UI | <http://localhost:8000/docs> |
| ReDoc | <http://localhost:8000/redoc> |
| PostgreSQL | `localhost:5432` |

Health probes: `GET /health` (liveness) and `GET /health/ready` (database
reachability). The API is served at `/api/v1`; the client reads
`VITE_API_BASE_URL` and defaults to API mode.

---

## N. Testing & Quality

### Backend

```bash
cd backend
python -m pytest -q
```

The suite runs against a temporary SQLite file and a temporary mailbox — it
never touches a development database and never calls Gemini. It currently
contains **304 passing tests** covering authentication, CSRF/refresh rotation,
article CRUD and ownership, publishing transitions, studio visibility,
recommendations, AI validation and failure mapping, admin bootstrap and docs.

### Frontend

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint . --ext ts,tsx --report-unused-disable-directives --max-warnings 0
npm run build
```

All three gates pass. There is no frontend unit-test runner in this repository;
behaviour is covered by TypeScript, ESLint, the production build and browser
end-to-end journeys.

### CI

`.github/workflows/ci.yml` runs on pushes to `main`/`feature/**` and on pull
requests:

- **Backend** — install `requirements.txt`, then `pytest -q`.
- **Frontend** — `npm ci`, TypeScript check, ESLint with zero warnings, and a
  production build.

No deployment pipeline and no secrets are required.

---

## O. Docker

```bash
cp .env.example .env
# edit SECRET_KEY (and the database password) in .env
docker compose up --build
```

Compose runs three services — PostgreSQL 16, the API (which applies
`alembic upgrade head` before starting) and an nginx-served web client. It is
configured for **development**: `ENVIRONMENT=development` and non-Secure cookies
because the client runs on plain HTTP.

For production, run the images behind TLS, set `ENVIRONMENT=production` (Secure
cookies are then enforced), and provide real email and secret values. The frontend
image builds with `VITE_DATA_MODE=api` and `VITE_AUTH_MODE=api`.

---

## P. Git Workflow

- `main` — the protected integration branch.
- `feature/<name>` — one branch per feature or finalization pass.
- Conventional, imperative commit subjects (`feat: …`, `fix: …`, `docs: …`).

Recommended loop:

```bash
git switch -c feature/my-change
# make changes
git add -p
git commit -m "feat: describe the change"
git push -u origin feature/my-change
# open a pull request; CI must pass before merging
```

`.gitignore` excludes `.env` files, virtual environments, `node_modules`, build
output and development mail. Only `*.env.example` templates are tracked. Never
commit a real `SECRET_KEY`, database password or `GEMINI_API_KEY`.

---

## Q. Limitations

- **No live Gemini verification in CI.** Tests use a deterministic fake; a real
  key is required to exercise the provider locally.
- **No vector search or embeddings.** Recommendations are deterministic rules,
  not semantic similarity.
- **Views are not tracked.** `views_count` exists but is not incremented, so
  popularity leans on likes.
- **Author self-publish.** Authors may publish their own articles; remove the
  ownership branch in `ArticleService.publish` for a strict editorial gate.
- **Role changes are CLI-only.** The admin console is read-only for accounts; no
  HTTP endpoint changes a role.
- **Rate limiting is per process.** A multi-instance deployment needs a shared
  store (e.g. Redis) behind the same `enforce_rate_limit` interface.
- **Email is a development adapter** (`file`/`null`); wire a real provider for
  production.
- **No background jobs.** AI metadata is a synchronous request with a timeout.
- **No frontend unit tests.** TypeScript, ESLint and the production build are the
  automated gates.

---

## R. Future Enhancements

- Exercise a real Gemini key against staging and tune prompts on a small
  editorial sample.
- Add view tracking to strengthen popularity and recommendations.
- Add reviewer actions (request changes) and notifications to the review queue.
- Move rate limiting to Redis for horizontal scaling.
- Add frontend component and end-to-end tests.
- Add a production email provider and a deployment pipeline.
- Add role-management workflows with a full audit trail.

---

## S. Author & Project Information

- **Author:** Mubarak
- **Repository:** <https://github.com/mubarak-cloudjune/TechBlog>
- **Documentation:** see [`IMPLEMENTATION_GUIDE.md`](IMPLEMENTATION_GUIDE.md) for
  layer-by-layer implementation notes and [`PROJECT_AUDIT.md`](PROJECT_AUDIT.md)
  for the preserved baseline audit.
- **Status:** active development; backend and frontend checks pass locally and in
  CI.

Contributions are welcome through feature branches and pull requests. Please keep
changes layered (router → service → repository), preserve ownership and role
checks, and never commit secrets.
