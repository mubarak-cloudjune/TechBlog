# TechBlog

**A full-stack AI-assisted technology publication.** TechBlog pairs a FastAPI +
PostgreSQL API with a React + TypeScript reading room, an authoring studio, a
permission-gated editorial console, and an explainable recommendation engine
that blends behavioural signals with local BGE-M3 embeddings stored in pgvector.

Groq is the only hosted AI provider. It is called **server-side only**, it
suggests metadata or answers questions about published articles, and it never
saves or publishes anything by itself. Embeddings are generated locally, so
article text never leaves the machine for vector search.

- Repository: <https://github.com/mubarak-cloudjune/TechBlog>
- Default branch: `main`
- License: not declared in this repository (add one before redistribution)

---

## Table of contents

- [A. Introduction](#a-introduction)
- [B. Feature highlights](#b-feature-highlights)
- [C. Technology stack](#c-technology-stack)
- [D. Architecture](#d-architecture)
- [E. Repository structure](#e-repository-structure)
- [F. Database design](#f-database-design)
- [G. Authentication and authorization](#g-authentication-and-authorization)
- [H. Article lifecycle and studio](#h-article-lifecycle-and-studio)
- [I. AI features (Groq)](#i-ai-features-groq)
- [J. Local embeddings and pgvector](#j-local-embeddings-and-pgvector)
- [K. Recommendations](#k-recommendations)
- [L. API reference](#l-api-reference)
- [M. Setup and installation](#m-setup-and-installation)
- [N. Environment variables](#n-environment-variables)
- [O. Running locally](#o-running-locally)
- [P. Testing and quality](#p-testing-and-quality)
- [Q. Docker](#q-docker)
- [R. Troubleshooting](#r-troubleshooting)
- [S. Git workflow](#s-git-workflow)
- [T. Limitations and future work](#t-limitations-and-future-work)
- [U. Author and project information](#u-author-and-project-information)

---

## A. Introduction

TechBlog is a production-shaped blogging platform built as a single repository
with two deployable services:

1. **`backend/`** — a FastAPI application using SQLAlchemy 2, Alembic and
   Pydantic v2, backed by PostgreSQL. It owns authentication, content,
   interactions, recommendations, AI assistance and administration.
2. **`frontend/`** — a React 18 + TypeScript single-page app built with Vite,
   styled with Tailwind CSS and wired with React Router, TanStack Query, Zustand
   and Axios.

The project keeps a strict one-way dependency direction:

```text
api (routers) → services → repositories → models → database
                        ↘ schemas (camelCase contracts)
```

- **Routers** parse HTTP input, declare contracts and delegate.
- **Services** own business rules, authorization and transaction boundaries.
- **Repositories** query and flush; they never commit or authorize.
- **Responses** are camelCase (`CamelModel`); Python stays snake_case.
- **The browser** never receives an AI key, a database credential or a password
  hash.

---

## B. Feature highlights

- Cookie-first authentication with HttpOnly access/refresh cookies, refresh-token
  rotation with reuse detection, double-submit CSRF and an Origin allow-list.
- Argon2 password hashing, email verification and password-reset one-time codes.
- Four roles — `reader`, `author`, `editor`, `admin` — enforced on the server.
- Structured JSONB articles with sections, callouts and optional code blocks.
- Draft → in review → published → archived workflow with explicit endpoints.
- PostgreSQL full-text search, category/tag/topic filtering, featured and
  trending feeds.
- Bookmarks, likes with transactional counters, reading history and progress,
  followed topics and followed authors.
- Authoring studio with status filters and a live article preview.
- Editorial console for overview metrics, the review queue, accounts and
  taxonomy.
- **Groq** metadata suggestions plus article-grounded chat, summaries and concept
  explanations. Suggestions are never persisted automatically.
- **Local BGE-M3** section embeddings stored with **pgvector**, used to blend
  semantic similarity into recommendations. Missing vectors degrade gracefully
  to the deterministic scorer.
- Idempotent demo seeding and a development-only admin bootstrap CLI.

---

## C. Technology stack

| Layer | Technology |
|---|---|
| Backend framework | FastAPI 0.165, Uvicorn |
| Data / validation | SQLAlchemy 2.1, Pydantic 2.14, Pydantic Settings |
| Database | PostgreSQL 18 (16+ supported), psycopg 3 |
| Migrations | Alembic 1.20 (8 linear revisions) |
| Security | PyJWT, pwdlib + Argon2, HttpOnly cookies, CSRF |
| AI provider | **Groq** (`openai/gpt-oss-20b`) over its OpenAI-compatible API |
| Embeddings | `sentence-transformers` + `BAAI/bge-m3`, 1024 dimensions |
| Vector store | pgvector (`vector` extension) |
| Frontend | React 18, TypeScript 5.7, Vite 6, Tailwind CSS 3.4 |
| Client data | TanStack Query 5, Zustand 5, Axios, React Hook Form + Zod |
| Tests / quality | pytest, ESLint, TypeScript, production Vite build |

---

## D. Architecture

```mermaid
flowchart TD
    subgraph Browser["Browser — React SPA"]
        Pages["Pages and components"]
        Hooks["TanStack Query hooks"]
        Store["Zustand store"]
        Axios["Axios client<br/>cookies + X-CSRF-Token"]
        Pages --> Hooks
        Pages --> Store
        Hooks --> Axios
    end

    subgraph API["FastAPI backend"]
        Routers["Routers<br/>app/api/v1/endpoints"]
        Deps["Dependencies<br/>auth + service providers"]
        Services["Services<br/>rules, authorization, transactions"]
        Repos["Repositories<br/>SQLAlchemy queries"]
        Models["Models<br/>SQLAlchemy entities"]
        Schemas["Pydantic schemas<br/>camelCase contracts"]
        Routers --> Deps
        Routers --> Schemas
        Routers --> Services
        Services --> Repos
        Repos --> Models
    end

    subgraph AI["AI and retrieval"]
        Groq["Groq API<br/>chat + JSON metadata"]
        Local["Local BGE-M3<br/>sentence-transformers"]
        Vector["pgvector<br/>article_embeddings"]
    end

    DB[("PostgreSQL")]

    Axios -->|"JSON over HTTP"| Routers
    Models --> DB
    Services -->|"server-side key only"| Groq
    Services --> Local
    Local --> Vector
    Vector --> DB
```

**Trust boundaries**

- The Groq key lives only in the backend environment. It is never sent to the
  browser, never written to logs, and never returned by any endpoint.
- Article text sent to Groq is bounded (20,000 characters by default) and only
  leaves the server for the explicit AI endpoints.
- Embeddings are computed locally and stored in PostgreSQL; no embedding API is
  called.
- The frontend's role checks are cosmetic. Every privileged action is
  re-authorized by the API.

---

## E. Repository structure

```text
TechBlog/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── dependencies.py          # auth + request-scoped service providers
│   │   │   └── v1/
│   │   │       ├── router.py            # mounts every v1 router
│   │   │       └── endpoints/           # articles, authors, studio, admin, ai, ...
│   │   ├── core/                        # config, security, permissions, rate limits
│   │   ├── database/                    # engine, session, declarative base
│   │   ├── models/                      # SQLAlchemy entities
│   │   ├── repositories/                # query layer (no commits)
│   │   ├── schemas/                     # Pydantic request/response models
│   │   ├── services/                    # business logic + orchestration
│   │   ├── cli/                         # operator commands (admin bootstrap)
│   │   └── main.py                      # app factory, CORS, OpenAPI metadata
│   ├── migrations/                      # Alembic environment + versions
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
│   │   ├── services/                    # Axios clients
│   │   ├── store/                       # Zustand app/reader state
│   │   ├── routes/AppRouter.tsx         # route map
│   │   └── types/                       # shared TypeScript contracts
│   ├── vite.config.ts
│   ├── Dockerfile
│   ├── nginx.conf
│   └── .env.example
├── docker-compose.yml                   # PostgreSQL (pgvector) + API + web client
├── .env.example                         # Compose environment template
├── .github/workflows/ci.yml             # backend + frontend CI
├── IMPLEMENTATION_GUIDE.md              # implementation notes
├── HEALTH_REPORT.md                     # latest verification report
├── PROJECT_AUDIT.md                     # preserved baseline audit
└── README.md
```

---

## F. Database design

PostgreSQL is the runtime database; the test suite uses a temporary SQLite file.
The current head has **20 application tables** (plus `alembic_version`) across
**8 linear Alembic revisions**.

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
    ARTICLES ||--o{ ARTICLE_EMBEDDINGS : "has section vectors"
```

**Integrity rules**

- `articles.category_id` and `articles.author_id` are `RESTRICT`: content is
  never silently deleted as a side effect.
- `article_tags` cascades on tag deletion; articles are untouched.
- `article_embeddings` cascades on article deletion.
- `users.id`, `authors.id`, `articles.id` and `article_embeddings.id` are UUIDs.
- Article bodies are structured JSON sections validated by Pydantic.

**Migration chain**

| Revision | Purpose |
|---|---|
| `b2add18c37c3` | Initial users and posts schema |
| `c8e2a4f19b3d` | Phase 2 authentication |
| `d4a7c1e9f2b8` | Phase 3 articles, authors, categories, tags |
| `e5b8d2f4a1c6` | Phase 4 reader interactions |
| `f2b7c4d8e9a1` | Phase 6 newsletter and contact |
| `9c1a7f5d2b30` | `vector` extension + `article_embeddings` |
| `ab41d7e9c326` | `email_verification_tokens.attempts` |
| `c4a8f0d1e632` | `demo_seed_records` manifest (head) |

```bash
cd backend
alembic upgrade head      # apply
alembic current           # show active revision
alembic downgrade -1      # roll back one revision
alembic check             # detect model/migration drift
```

> The embedding migration requires the `vector` extension to be installed in the
> PostgreSQL server. See [Local embeddings and pgvector](#j-local-embeddings-and-pgvector).

---

## G. Authentication and authorization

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
  re-authorized on the server.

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

## H. Article lifecycle and studio

```mermaid
stateDiagram-v2
    [*] --> draft: create
    draft --> in_review: submit-review
    in_review --> published: publish (editor/admin or owner)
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
| `GET` | `/api/v1/articles/mine` | Caller's articles; editors/admins see all, filterable by `status` |
| `POST` | `/api/v1/authors/me` | Idempotently link an author profile to the account |

**Frontend routes**

- `/studio` — list, status filters, publish/submit/delete actions
- `/studio/new` — create draft, save, or save and publish
- `/studio/:id` — load by id (works for drafts)
- `/write`, `/articles/:slug/edit` — legacy aliases kept working

---

## I. AI features (Groq)

Groq is the only hosted AI provider. It powers four features, all server-side:

| Feature | Endpoint | Behaviour |
|---|---|---|
| Metadata suggestions | `POST /api/v1/ai/metadata` | Title, subtitle, excerpt, SEO description, tags, category, reading level/time |
| Article chat | `POST /api/v1/ai/articles/{slug}/chat` | Answers grounded in the published article and its vectors |
| Summary | `POST /api/v1/ai/articles/{slug}/summarize` | Short, key-takeaways or important-concepts summary |
| Concept explainer | `POST /api/v1/ai/articles/{slug}/explain` | Beginner or technical explanation |

**Suggestions are never persisted.** The metadata endpoint returns a validated
object; the editor applies it locally and saves through
`PATCH /api/v1/articles/{id}`. Nothing is published automatically.

### Configuration (server only)

```dotenv
GROQ_API_KEY=                 # leave empty to disable hosted AI
GROQ_API_BASE_URL=https://api.groq.com/openai/v1
GROQ_MODEL=openai/gpt-oss-20b
GROQ_MAX_TOKENS=2048          # reasoning + JSON answer share this budget
GROQ_REASONING_EFFORT=low     # gpt-oss only: low | medium | high
GROQ_TEMPERATURE=0.3
GROQ_TIMEOUT_SECONDS=30
GROQ_MAX_INPUT_CHARS=20000
RATE_LIMIT_AI_METADATA=10
RATE_LIMIT_AI_METADATA_WINDOW_SECONDS=300
```

When `GROQ_API_KEY` is empty, AI endpoints fail closed with
`503 AI_NOT_CONFIGURED`. `GET /api/v1/ai/status` reports only `configured`,
`provider`, `model`, the feature list and embedding readiness; it never returns
the key.

### Request / response

`POST /api/v1/ai/metadata` (author/editor/admin only):

```json
{
  "title": "Optional working title",
  "content": "Plain-text draft body, at least 40 characters",
  "category": "artificial-intelligence",
  "tags": ["Inference"]
}
```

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
  "model": "openai/gpt-oss-20b",
  "provider": "groq"
}
```

### Safety and failure handling

- **Key:** backend only, sent as an `Authorization: Bearer …` header; never in a
  query string, response or frontend build, and never logged.
- **Size:** content is capped at 20,000 characters at both schema and service
  level.
- **Timeout:** every provider call honours `GROQ_TIMEOUT_SECONDS`, with one
  bounded retry for transient failures.
- **JSON mode:** requests use Groq's `response_format: json_object`. If a
  reasoning model exhausts its budget before emitting JSON
  (`json_validate_failed`), the client retries once in free-form mode; the
  prompt already requests JSON and the parser tolerates fenced output.
- **Validation:** fenced code is stripped, the shape is validated, and unusable
  output is rejected.
- **Vocabulary mapping:** suggested tags map onto existing tag rows and unknown
  tags are dropped; category suggestions must match an existing slug.
- **Failure codes:** empty key → `503 AI_NOT_CONFIGURED`; timeout → `502
  AI_TIMEOUT`; unreachable → `502 AI_UNAVAILABLE`; malformed/empty output → `502
  AI_INVALID_RESPONSE` / `AI_EMPTY_RESPONSE`; provider `429` → `429
  AI_QUOTA_EXCEEDED` with `Retry-After`.
- **Rate limit:** per-account sliding window (default 10 requests / 5 minutes)
  on top of the provider quota.
- **Test seam:** `AiMetadataService` and `ArticleAiService` accept any object with
  `generate_json` / `generate_text`, so tests inject a deterministic fake and
  never call Groq.

---

## J. Local embeddings and pgvector

Article section vectors are generated locally with **BAAI/bge-m3** (1024
dimensions) and stored in `article_embeddings.embedding` (`vector(1024)`).

- Embeddings are refreshed when a published article is created, updated,
  published or archived.
- The refresh is best-effort: a failure never blocks publishing.
- Identical section content is skipped via a SHA-256 `content_hash`.
- When the `vector` extension or `article_embeddings` table is missing, semantic
  retrieval is skipped with a single warning and the deterministic recommendation
  path is used. Nothing returns a 500.

### Installing pgvector

**Option 1 — Docker (recommended for a clean environment).** The compose file
already uses the `pgvector/pgvector:pg16` image, which ships the extension.

**Option 2 — native PostgreSQL on Windows.** pgvector is not bundled with the
PostgreSQL installer. You need `vector.dll` plus the extension SQL files.

The verified build for this machine is pgvector **0.8.7 for PostgreSQL 18 x64**
from <https://github.com/1Henryc/pgvector-windows-binaries/releases/tag/v0.8.7>.
Verify the published SHA-256 before using any third-party binary:

```powershell
# Download the zip and SHA256SUMS.txt from the release, then:
(Get-FileHash .\pgvector-v0.8.7-pg18-windows-x64.zip -Algorithm SHA256).Hash
# Expected: 54E767B3F6F1B9A2B61363F999D1CC090A975831B9A052487D2DCA65456EE925
```

**2a. Standard install (needs an elevated shell).**

```powershell
# Run PowerShell as Administrator
$zip = 'C:\path\to\pgvector-v0.8.7-pg18-windows-x64.zip'
$tmp = "$env:TEMP\pgvector-extract"
Expand-Archive $zip -DestinationPath $tmp -Force
Copy-Item "$tmp\lib\vector.dll" 'C:\Program Files\PostgreSQL\18\lib\' -Force
Copy-Item "$tmp\share\extension\*" 'C:\Program Files\PostgreSQL\18\share\extension\' -Force
Restart-Service postgresql-x64-18
```

Then, as the database superuser:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

**2b. No-admin alternative (used on this machine).** PostgreSQL 18 supports
`extension_control_path`, so the files can live in a directory the service
account can read (for example `C:\Users\Public\pgvector\18`):

```powershell
$dest = 'C:\Users\Public\pgvector\18'
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Expand-Archive $zip -DestinationPath $dest -Force
```

```sql
ALTER SYSTEM SET dynamic_library_path = '$libdir;C:/Users/Public/pgvector/18/lib';
ALTER SYSTEM SET extension_control_path = '$system;C:/Users/Public/pgvector/18/share';
SELECT pg_reload_conf();
CREATE EXTENSION IF NOT EXISTS vector;
```

`extension_control_path` points at the directory that contains `extension/`
(PostgreSQL appends that segment automatically). The `$libdir` and `$system`
entries keep the bundled extensions working. To undo:

```sql
ALTER SYSTEM RESET dynamic_library_path;
ALTER SYSTEM RESET extension_control_path;
SELECT pg_reload_conf();
```

**Option 3 — build from source.** With Visual Studio Build Tools and `nmake`:

```powershell
git clone --branch v0.8.7 https://github.com/pgvector/pgvector.git
cd pgvector
$env:PGROOT = 'C:\Program Files\PostgreSQL\18'
nmake /F Makefile.win
nmake /F Makefile.win install
```

After the extension is available, apply the migration:

```powershell
cd backend
.\TechBlog\Scripts\python.exe -m alembic upgrade head
```

> Embedding model weights are downloaded on first use and cached by
> `sentence-transformers`. Publishing still works if the download fails.

---

## K. Recommendations

`GET /api/v1/users/me/recommendations` is deterministic and anonymous-friendly.
When vectors exist, BGE-M3 similarity is blended in; otherwise the behavioural
score stands alone.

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
| Semantic similarity to engaged articles | up to `+10` |

Only published articles are scored; the pool is the newest 400 published rows.
Each item returns `score`, human-readable `reasons` and stable `reasonCodes`.
Guests and accounts with no signals receive a fallback with
`personalized: false`.

`GET /api/v1/articles/{slug}/related` returns similar published articles, using
the article's averaged section vector when available and a category/popularity
fallback otherwise.

---

## L. API reference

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
| Authors and following | `/api/v1/authors*` |
| Categories | `/api/v1/categories*` |
| Tags | `/api/v1/tags*` |
| Topics | `/api/v1/topics*` |
| Authoring studio | `/api/v1/studio/*` |
| Recommendations | `/api/v1/users/me/recommendations`, `/api/v1/articles/{slug}/related` |
| AI | `/api/v1/ai/status`, `/api/v1/ai/metadata`, `/api/v1/ai/articles/{slug}/*` |
| Administration | `/api/v1/admin/overview`, `/api/v1/admin/users` |
| Newsletter and contact | `/api/v1/newsletter/*`, `/api/v1/contact` |
| Health | `/health`, `/health/ready` |

The error envelope is stable:

```json
{ "error": { "code": "…", "message": "…", "details": {} }, "message": "…" }
```

---

## M. Setup and installation

**Prerequisites:** Python 3.11+ (developed on 3.14), Node.js 20+,
PostgreSQL 16+ with the `vector` extension (or Docker).

### Backend

```powershell
cd backend
python -m venv TechBlog
.\TechBlog\Scripts\python.exe -m pip install -r requirements.txt

Copy-Item .env.example .env         # set DATABASE_URL, SECRET_KEY, GROQ_API_KEY
.\TechBlog\Scripts\python.exe -m alembic upgrade head
.\TechBlog\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

```bash
# macOS / Linux equivalent
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Create the database first if it does not exist:

```powershell
& 'C:\Program Files\PostgreSQL\18\bin\createdb.exe' -U postgres techblog
```

### Frontend

```powershell
cd frontend
Copy-Item .env.example .env.local
npm ci
npm run dev -- --host 127.0.0.1 --port 5173
```

### Seed content and create an administrator

```powershell
cd backend
.\TechBlog\Scripts\python.exe -m scripts.seed
.\TechBlog\Scripts\python.exe -m app.cli.bootstrap_admin --email admin@techblog.local --name "Admin"
```

The seed is idempotent: it skips any slug that already exists and never deletes
user data.

---

## N. Environment variables

Backend (`backend/.env`) — see [`backend/.env.example`](backend/.env.example):

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | SQLAlchemy URL, e.g. `postgresql+psycopg://user:pw@host:5432/techblog` |
| `SECRET_KEY` | JWT signing key (required, never commit it) |
| `JWT_ALGORITHM` | JWT signing algorithm (default `HS256`) |
| `ENVIRONMENT` | `development` / `test` / `staging` / `production` |
| `FRONTEND_URL` | The credentialed browser origin trusted by CORS and CSRF |
| `EXTRA_CORS_ORIGINS` | Optional JSON array of additional trusted origins |
| `ACCESS_TOKEN_EXPIRE_MINUTES` / `REFRESH_TOKEN_EXPIRE_DAYS` | Session lifetimes |
| `COOKIE_SECURE` / `COOKIE_SAMESITE` / `COOKIE_DOMAIN` | Cookie attributes |
| `EMAIL_BACKEND` | `file` (development outbox), `smtp` or `null` |
| `DEV_MAIL_DIR` | Where the development email adapter writes `outbox.jsonl` |
| `EMAIL_FROM` / `CONTACT_INBOX` | Notification branding and editorial inbox |
| `EXPOSE_DEV_CODES` | Returns one-time codes in non-production responses |
| `RATE_LIMIT_*` | In-process limits for auth, OTP and AI |
| `GROQ_API_KEY` | Server-side Groq key; empty disables hosted AI |
| `GROQ_API_BASE_URL` / `GROQ_MODEL` | Provider endpoint and model |
| `GROQ_MAX_TOKENS` / `GROQ_TEMPERATURE` / `GROQ_TIMEOUT_SECONDS` | Generation limits |
| `GROQ_REASONING_EFFORT` | `low`/`medium`/`high` for gpt-oss models |
| `GROQ_MAX_INPUT_CHARS` | Maximum draft/context characters sent to Groq |
| `EMBEDDING_*` | Local model, dimension, device, batch size and enable flag |

Frontend (`frontend/.env.local`):

| Variable | Purpose |
|---|---|
| `VITE_DATA_MODE` | `api` (default) or `mock` |
| `VITE_AUTH_MODE` | `api` for the HttpOnly-cookie session flow |
| `VITE_API_BASE_URL` | Must include `/api/v1`, e.g. `http://127.0.0.1:8000/api/v1` |

The API trusts `http://localhost:5173` and `http://127.0.0.1:5173` in
development. Any other origin must be set as `FRONTEND_URL` and match the
browser's `Origin` exactly (scheme and port included).

> If an older `.env` still uses `ALGORITHM=…`, the value is ignored; rename it to
> `JWT_ALGORITHM`. The default is already `HS256`.

---

## O. Running locally

| Service | URL |
|---|---|
| Web client | <http://localhost:5173> |
| API | <http://localhost:8000> |
| Swagger UI | <http://localhost:8000/docs> |
| ReDoc | <http://localhost:8000/redoc> |
| PostgreSQL | `localhost:5432` |

Health probes: `GET /health` (liveness) and `GET /health/ready` (database
reachability). AI readiness: `GET /api/v1/ai/status`.

Start the backend and frontend in two terminals:

```powershell
# terminal 1
cd backend
.\TechBlog\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# terminal 2
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

---

## P. Testing and quality

### Backend

```powershell
cd backend
.\TechBlog\Scripts\python.exe -m pytest -q
```

The suite runs against a temporary SQLite file and a temporary mailbox — it never
touches a development database and never calls Groq. It currently contains
**311 passing tests** covering authentication, CSRF/refresh rotation, article
CRUD and ownership, publishing transitions, studio visibility, recommendations,
embedding fallbacks, AI validation and failure mapping, admin bootstrap and docs.

### Frontend

```powershell
cd frontend
npm run lint
npm run build        # tsc -b && vite build
npm run typecheck    # optional standalone TypeScript check
```

All gates pass locally. There is no frontend unit-test runner in this repository;
behaviour is covered by TypeScript, ESLint, the production build and browser
journeys.

### CI

`.github/workflows/ci.yml` runs on pushes to `main`/`feature/**` and on pull
requests:

- **Backend** — install `requirements.txt`, then `pytest -q` (Python 3.13).
- **Frontend** — `npm ci`, TypeScript check, ESLint with zero warnings, and a
  production build (Node 22).

No deployment pipeline and no secrets are required.

---

## Q. Docker

```bash
cp .env.example .env
# edit SECRET_KEY and the database password in .env
docker compose up --build
```

Compose runs three services — PostgreSQL 16 with **pgvector**, the API (which
applies `alembic upgrade head` before starting) and an nginx-served web client.
It is configured for **development**: `ENVIRONMENT=development` and non-Secure
cookies because the client runs on plain HTTP.

For production, run the images behind TLS, set `ENVIRONMENT=production` (Secure
cookies are then enforced), and provide real email and secret values. The
frontend image builds with `VITE_DATA_MODE=api` and `VITE_AUTH_MODE=api`.

---

## R. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `extension "vector" is not available` during `alembic upgrade head` | pgvector is not installed in the server. Follow [Installing pgvector](#installing-pgvector), then re-run the migration. |
| `could not access file "$libdir/vector"` | `vector.dll` is not on `dynamic_library_path`. Re-check the path and `SELECT pg_reload_conf();`. |
| AI returns `503 AI_NOT_CONFIGURED` | `GROQ_API_KEY` is empty. Add it to `backend/.env` and restart the API. |
| AI returns `502 AI_PROVIDER_ERROR` | The provider rejected the request. Check `GROQ_MODEL` is available on your Groq account (`GET https://api.groq.com/openai/v1/models`). |
| AI returns `502 AI_INVALID_RESPONSE` | The model emitted unusable JSON. The client already retries once; reduce `GROQ_MAX_INPUT_CHARS` or lower `GROQ_TEMPERATURE`. |
| Recommendations lack semantic reasons | `article_embeddings` is empty (vectors are generated on publish) or the embedding model is disabled. The deterministic path still works. |
| Login works but writes fail with 403 | The CSRF cookie/header pair is missing. Call `GET /api/v1/auth/csrf` first and echo `X-CSRF-Token`. |
| CORS error in the browser | The exact origin must be `FRONTEND_URL` (or a development localhost origin). No wildcards with credentials. |

---

## S. Git workflow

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
commit a real `SECRET_KEY`, database password or `GROQ_API_KEY`.

---

## T. Limitations and future work

- **AI is optional and synchronous.** There is no background job queue; AI
  calls are bounded request/response operations with a timeout.
- **No live Groq verification in CI.** Tests use a deterministic fake; a real
  key is required to exercise the provider locally.
- **Embedding generation is lazy.** Vectors are created on publish/update and
  require a one-time model download; the app degrades gracefully without them.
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
- **No frontend unit tests.** TypeScript, ESLint and the production build are the
  automated gates.

Planned improvements:

- Add view tracking to strengthen popularity and recommendations.
- Add reviewer actions (request changes) and notifications to the review queue.
- Move rate limiting to Redis for horizontal scaling.
- Add frontend component and end-to-end tests.
- Add a production email provider and a deployment pipeline.
- Add role-management workflows with a full audit trail.

---

## U. Author and project information

- **Author:** Mubarak
- **Repository:** <https://github.com/mubarak-cloudjune/TechBlog>
- **Documentation:** see [`IMPLEMENTATION_GUIDE.md`](IMPLEMENTATION_GUIDE.md) for
  layer-by-layer implementation notes, [`HEALTH_REPORT.md`](HEALTH_REPORT.md)
  for the latest verification results, and [`PROJECT_AUDIT.md`](PROJECT_AUDIT.md)
  for the preserved baseline audit.
- **Status:** active development; backend tests and frontend checks pass locally
  and in CI.

Contributions are welcome through feature branches and pull requests. Please keep
changes layered (router → service → repository), preserve ownership and role
checks, and never commit secrets.
