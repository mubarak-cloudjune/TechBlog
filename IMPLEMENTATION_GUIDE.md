# TechBlog Implementation Guide

This document describes the AI editorial features added on top of the existing
TechBlog stack. It is intentionally implementation-focused: what exists, how the
layers fit together, how to run it, and what is deliberately out of scope.

- **Frontend:** React 18 + TypeScript + Vite + Tailwind + React Router + TanStack Query + Zustand + Axios
- **Backend:** FastAPI + Pydantic v2 + SQLAlchemy 2 + Alembic + Psycopg
- **Database:** PostgreSQL (SQLite is supported only for the test suite)
- **AI provider:** Google Gemini, server-side only
- **No** vector database, embeddings, background queue, RAG pipeline or autonomous agent

---

## 1. Architecture

```mermaid
flowchart TD
    subgraph Frontend["React SPA"]
        P["pages"]
        H["TanStack Query hooks"]
        S["services (Axios)"]
        Z["Zustand store"]
        P --> H
        P --> Z
        H --> S
    end

    S -->|"cookies + X-CSRF-Token"| R

    subgraph Backend["FastAPI"]
        R["routers<br/>app/api/v1/endpoints"]
        D["dependencies<br/>auth + service providers"]
        SV["services<br/>rules, authorization, orchestration"]
        RP["repositories<br/>SQLAlchemy queries, flush only"]
        M["models"]
        SC["schemas<br/>camelCase contracts"]
        R --> D
        R --> SC
        R --> SV
        SV --> RP
        RP --> M
    end

    M --> PG[("PostgreSQL")]
    SV -->|"server-side key"| G["Google Gemini"]
```

Dependency direction (imports only flow downward):

```mermaid
flowchart LR
    endpoints --> schemas
    endpoints --> dependencies
    dependencies --> services
    services --> repositories
    services --> schemas
    repositories --> models
    models --> database
```

Rules enforced by the code:

- Routers only parse input, enforce HTTP concerns and call services.
- Services own business rules and authorization decisions.
- Repositories never commit; the service/endpoint boundary owns transactions.
- Dependencies wire authentication and construct request-scoped services.
- The React client never talks to the database and never receives a Gemini key.
- Roles come from `users.role`; ownership is derived from the article's author
  profile (`authors.user_id`), never from a request field.

---

## 2. Folder map

```
backend/
  app/
    api/
      dependencies.py            request-scoped service/user dependencies
      v1/
        router.py                mounts every v1 router
        endpoints/
          articles.py            article CRUD + publishing workflow
          authors.py             author profiles incl. POST /authors/me
          studio.py              NEW studio profile + article listing
          recommendations.py     NEW GET /users/me/recommendations
          ai.py                  NEW GET /ai/status + POST /ai/metadata
          ...
    core/
      config.py                  settings incl. Gemini + AI rate limits
      permissions.py             role and ownership rules
      exceptions.py              error envelope incl. UpstreamAIError
      ratelimit.py               sliding-window limiter
      cookies.py / csrf.py       HttpOnly sessions + double-submit CSRF
    models/                      SQLAlchemy entities
    repositories/                queries only
    schemas/                     Pydantic contracts (camelCase responses)
    services/
      article_service.py         CRUD, workflow, ownership checks
      admin_service.py           NEW read-only editorial overview + user directory
      recommendation_service.py  NEW deterministic recommender
      ai_metadata_service.py     NEW Gemini metadata orchestration
      ai_prompts.py              NEW prompt templates
      gemini_client.py           NEW minimal REST client / test seam
      ai_service.py              safe readiness/status wrapper
      admin_bootstrap_service.py NEW development-only admin bootstrap
    cli/
      bootstrap_admin.py         NEW operator command
  scripts/seed.py                idempotent demo catalogue seed
  tests/                         pytest suite (no live AI calls)

frontend/
  src/
    pages/
      StudioPage.tsx             NEW studio list / review queue
      ArticleEditorPage.tsx      create, edit, AI assist
      AdminPage.tsx              NEW editorial console (overview/review/users/taxonomy)
      RecommendedPage.tsx        server-driven recommendations
      DashboardPage.tsx          reader dashboard + "My Articles"
    services/
      articleService.ts          articles, studio, recommendations, AI metadata
      adminService.ts            NEW admin overview, users, taxonomy writes
    hooks/
      useArticles.ts             TanStack Query wrappers
    routes/AppRouter.tsx         /studio, /studio/new, /studio/:id, /admin (+ aliases)
    types/index.ts               recommendation / studio / AI / admin contracts
```

---

## 3. Database and relationships

No new tables or migrations were added. The feature reuses the existing schema
(18 tables: 15 entities + 3 association tables).

Key relationships relevant to this work:

```
users 1 ── 0..1 authors            (authors.user_id, unique, nullable)
users 1 ── * bookmarks             (bookmarks.user_id)
users 1 ── * likes                 (likes.user_id)
users 1 ── * reading_history       (reading_history.user_id)
users * ── * topics                (user_topics)
users * ── * authors               (author_followers)

categories 1 ── * articles         (articles.category_id, RESTRICT)
authors    1 ── * articles         (articles.author_id, RESTRICT)
articles   * ── * tags             (article_tags)
```

Article workflow:

```
draft ──submit-review──▶ in_review ──publish──▶ published ──archive──▶ archived
```

- Authors may create and edit their own articles.
- Authors may publish their own articles in this build (kept from the existing
  uncommitted authoring flow); editors/admins may publish or archive any article.
- A reader has no author profile until `POST /authors/me` links one.

---

## 4. Authentication and authorization

The existing session model is unchanged:

1. `GET /api/v1/auth/csrf` sets the readable `aether_csrf_token` cookie.
2. Signup/signin set HttpOnly `aether_access_token` (15 min) and
   `aether_refresh_token` (7 days) cookies.
3. Unsafe cookie-authenticated requests require `X-CSRF-Token`; the Origin
   allow-list is checked as well.
4. Refresh rotates tokens and detects reuse; all sessions can be revoked.
5. Passwords use Argon2. Email verification and password-reset OTPs are
   preserved.
6. Bearer tokens remain available for scripts/tests and are exempt from CSRF.

Roles: `reader`, `author`, `editor`, `admin`.

- `WRITING_ROLES = author | editor | admin`
- `EDITORIAL_ROLES = editor | admin`
- Article ownership is `article.author.user_id == current_user.id`.
- Studio visibility: authors see only their own rows; editors/admins see the
  whole workspace. A draft is 404 for anyone else.
- Frontend roles are never trusted: every studio/AI call is re-authorized on the
  server.

### Admin bootstrap

There is no public admin-registration endpoint. Use the operator CLI:

```powershell
cd backend
.\TechBlog\Scripts\python.exe -m app.cli.bootstrap_admin `
  --email admin@techblog.local --name "Admin"
```

- Refuses production; staging requires `--allow-staging`.
- Prompts for a password (never echoed, never printed, never hardcoded).
- Idempotent: re-running promotes the same account and does not reset an
  existing password.
- Optionally creates/links an author profile (`--no-author-profile` disables it).
- The account is linked to a real `authors` row so it can publish immediately.

---

## 5. Article CRUD and studio workflow

### Backend endpoints used by the studio

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/v1/studio/me` | Can the caller write? Is an author profile linked? |
| `GET` | `/api/v1/studio/articles` | My articles (editors: full workspace), filterable by `status` |
| `GET` | `/api/v1/studio/articles/{id}` | Load one article for editing; drafts are owner/editor only |
| `POST` | `/api/v1/articles` | Create draft or in-review article |
| `PATCH` | `/api/v1/articles/{id}` | Edit title/body/taxonomy (status is rejected here) |
| `POST` | `/api/v1/articles/{id}/submit-review` | draft → in_review |
| `POST` | `/api/v1/articles/{id}/publish` | Publish |
| `POST` | `/api/v1/articles/{id}/archive` | Archive |
| `DELETE` | `/api/v1/articles/{id}` | Delete a draft or archive a published article |
| `GET` | `/api/v1/articles/mine` | Compatibility view of the caller's articles |
| `POST` | `/api/v1/authors/me` | Idempotently link an author profile to the account |

### Frontend routes

- `/studio` — list, status filters, publish/submit/delete actions
- `/studio/new` — create draft / save and publish
- `/studio/:id` — load by id (works for drafts)
- `/write` and `/articles/:slug/edit` — legacy aliases kept working

The editor builds structured sections (`heading`, `paragraphs`, `callout`,
optional `codeBlock`) and sends them through the same article endpoint the API
has always used. Nothing is written to the database by the AI assistant.

---

## 6. Recommendation algorithm

Endpoint: `GET /api/v1/users/me/recommendations?page=1&pageSize=12`

It is anonymous-friendly: guests receive a fallback instead of `401`.

### Signals

Read from existing tables, bounded per request:

- followed topics (`user_topics`)
- followed authors (`author_followers`)
- likes (`likes`)
- bookmarks (`bookmarks`)
- reading history (`reading_history`)

### Scoring (deterministic, no model)

| Rule | Weight |
| --- | --- |
| Article category matches a followed topic | `+8` |
| Article tag matches a followed topic | `+3` per matched tag (max 2) |
| Author is followed | `+10` |
| Category affinity from liked/saved/read articles | `+4` |
| Tag affinity from liked/saved articles | `+2` |
| Published in the last 14 days | `+2` |
| Published 15–30 days ago | `+1` |
| Popularity (`views/5000 + likes/50`, capped) | up to `+3` |
| Already read | `−6` |
| Already liked/bookmarked | `+0.5` |

Rules:

- Only published articles are scored.
- The pool is the newest 400 published articles, so latency is bounded.
- Ties are broken by the pool order (newest first); no randomness.
- Each item returns `score`, human-readable `reasons`, and stable `reasonCodes`.
- `personalized: false` for guests or accounts with no signals.
- Response includes live signal counts so the UI can explain the feed.
- Pagination is standard: `items`, `total`, `page`, `pageSize`, `totalPages`.

No embeddings, vector store or opaque model is involved. The frontend no longer
ranks articles client-side in API mode; it displays the server's reasons.

---

## 7. Gemini integration

### Configuration (server only)

`backend/.env` (never commit a real key):

```dotenv
GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.5-flash
GEMINI_API_BASE_URL=https://generativelanguage.googleapis.com/v1beta
GEMINI_TIMEOUT_SECONDS=20
GEMINI_MAX_INPUT_CHARS=20000
GEMINI_MAX_OUTPUT_TOKENS=1024
RATE_LIMIT_AI_METADATA=10
RATE_LIMIT_AI_METADATA_WINDOW_SECONDS=300
```

When `GEMINI_API_KEY` is empty, `POST /ai/metadata` fails closed with
`503 AI_NOT_CONFIGURED`. `GET /ai/status` reports only `configured`, `model` and
the available feature list; it never returns the key.

### Request / response

`POST /api/v1/ai/metadata` (author/editor/admin only)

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
  "model": "gemini-2.5-flash",
  "provider": "gemini"
}
```

### Safety and failure handling

- **Key:** backend only, sent as an `x-goog-api-key` header, never in a query
  string or response.
- **Size:** request model caps content at 20,000 characters; the service checks
  the configured ceiling again.
- **Timeout:** every provider call has `GEMINI_TIMEOUT_SECONDS`.
- **Validation:** the model must return a JSON object; fenced code is stripped,
  the shape is validated, and unusable output is rejected.
- **Vocabulary mapping:** suggested tags are mapped onto existing tag rows;
  unknown tags are dropped. Category suggestions must match an existing slug.
  This mirrors the article endpoint, which rejects unknown taxonomy.
- **Reading time:** accepted only when it is a plausible integer; otherwise it is
  estimated at ~220 words/minute.
- **Provider errors:** timeouts/unreachable → `502 AI_TIMEOUT` / `AI_UNAVAILABLE`;
  provider 429 → `429 AI_QUOTA_EXCEEDED` with `Retry-After`; malformed/empty
  output → `502 AI_INVALID_JSON` / `AI_EMPTY_RESPONSE`.
- **Rate limit:** per-account sliding window (default 10 requests / 5 minutes)
  on top of the provider quota.
- **No persistence / no publish:** the endpoint returns suggestions only. The
  editor applies them locally and saves through `PATCH /articles/{id}`.

### Test seam

`AiMetadataService` accepts any object with
`generate_json(system_instruction, prompt)`. Tests inject a deterministic fake,
so the suite never calls Google and never needs a key.

---

## 8. API endpoint summary added/changed

| Method | Path | Auth | Notes |
| --- | --- | --- | --- |
| `POST` | `/api/v1/authors/me` | any signed-in user | Idempotent author profile + reader→author promotion |
| `GET` | `/api/v1/articles/mine` | signed-in | Caller's articles, all statuses |
| `GET` | `/api/v1/studio/me` | signed-in | Studio capability flags |
| `GET` | `/api/v1/studio/articles` | signed-in | Owner rows; editors see all |
| `GET` | `/api/v1/studio/articles/{id}` | signed-in | Preview-safe detail |
| `GET` | `/api/v1/users/me/recommendations` | optional | Personalized or guest fallback |
| `GET` | `/api/v1/ai/status` | public | Safe readiness probe |
| `POST` | `/api/v1/ai/metadata` | author/editor/admin | Gemini suggestions, never persisted |
| `GET` | `/api/v1/admin/overview` | editor/admin | Publication counts, review preview, new accounts |
| `GET` | `/api/v1/admin/users` | editor/admin | Paginated, sanitised account directory |

Error envelope is unchanged:

```json
{ "error": { "code": "…", "message": "…", "details": {} }, "message": "…" }
```

---

## 9. Editorial administration

The `/admin` console is a thin, read-mostly surface over existing layers. It adds
no tables, no migration and no new write path.

```mermaid
sequenceDiagram
    participant Editor
    participant UI as AdminPage
    participant API as /admin/*
    participant Svc as AdminService
    participant Repo as Repositories

    Editor->>UI: open /admin
    UI->>API: GET /admin/overview
    API->>Svc: overview(current_user)
    Svc->>Svc: require_roles(EDITORIAL_ROLES)
    Svc->>Repo: counts + review queue + recent users
    Repo-->>Svc: rows
    Svc-->>API: AdminOverviewResponse
    API-->>UI: camelCase JSON (no hashes)
```

- **Overview:** account totals by role, article totals by workflow status,
  author/category/tag totals, a six-item in-review preview and the five newest
  accounts.
- **Review queue:** reuses `GET /studio/articles?status=in_review`; publish and
  archive call the existing workflow endpoints, so the same role checks apply.
- **Accounts:** `GET /admin/users` returns name, email, role, verification,
  active flag and join date. Password hashes and session tokens are never
  serialized. Role changes are deliberately not exposed over HTTP; use the CLI.
- **Taxonomy:** categories and tags are listed and mutated through the existing
  editor-only `/categories` and `/tags` endpoints.
- **Frontend gate:** the route renders an access message for non-editorial
  accounts, and the "Admin" nav item only appears for editors/admins. The server
  remains the sole authority.

---

## 10. Running locally

### Backend

```powershell
cd backend
.\TechBlog\Scripts\python.exe -m pip install -r requirements.txt
.\TechBlog\Scripts\python.exe -m alembic upgrade head
.\TechBlog\Scripts\python.exe -m uvicorn app.main:app --reload
```

Apply the existing migrations before first use. This feature adds no migration.
Seed demo content (idempotent, never deletes user data):

```powershell
.\TechBlog\Scripts\python.exe -m scripts.seed
```

Create an admin (development only):

```powershell
.\TechBlog\Scripts\python.exe -m app.cli.bootstrap_admin --email admin@techblog.local --name Admin
```

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Production build:

```powershell
npm run build
```

`VITE_DATA_MODE=api` and `VITE_AUTH_MODE=api` select the live backend. The
defaults in `apiClient.ts` already use API mode unless explicitly set to `mock`.

### Enabling Gemini

1. Put a real key in `backend/.env` as `GEMINI_API_KEY`.
2. Restart the backend.
3. Confirm `GET /api/v1/ai/status` returns `configured: true`.
4. Open `/studio`, write a section, and use **Suggest Metadata**.

Never commit `backend/.env` or paste a key into the frontend.

---

## 11. Testing

```powershell
cd backend
.\TechBlog\Scripts\python.exe -m pytest -q
```

Result at the time of writing: **304 passed**. The suite includes:

- article CRUD, ownership and publishing workflow
- cookie sessions, refresh rotation and reuse detection
- admin bootstrap creation/promotion and production refusal
- admin overview/user directory role gates, counts and credential omission
- studio listing/visibility (owner vs editor vs foreign drafts)
- recommendation scoring, followed-author reasons, guest fallback, drafts excluded
- Gemini prompt/response validation, malformed JSON, oversized input, role check,
  per-account rate limiting, and status secrecy
- OpenAPI tags/summaries and CORS

Frontend checks:

```powershell
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint . --ext ts,tsx --report-unused-disable-directives --max-warnings 0
npm run build
```

All three pass. There is no frontend unit-test runner in this repository.

---

## 12. Changed and added files

### Backend — added

- `app/api/v1/endpoints/studio.py`
- `app/api/v1/endpoints/recommendations.py`
- `app/api/v1/endpoints/ai.py`
- `app/api/v1/endpoints/admin.py`
- `app/schemas/studio.py`
- `app/schemas/recommendation.py`
- `app/schemas/ai.py`
- `app/schemas/admin.py`
- `app/services/recommendation_service.py`
- `app/services/ai_metadata_service.py`
- `app/services/ai_prompts.py`
- `app/services/gemini_client.py`
- `app/services/ai_service.py` (safe AI readiness)
- `app/services/admin_service.py`
- `app/services/admin_bootstrap_service.py`
- `app/cli/__init__.py`
- `app/cli/bootstrap_admin.py`
- `scripts/seed.py`
- `tests/integration/test_authoring_flow.py`
- `tests/integration/test_studio_recommendations_ai.py`

### Backend — modified

- `app/api/v1/router.py` — mount studio, recommendations, AI and admin
- `app/api/dependencies.py` — recommendation/AI/admin service dependencies
- `app/api/v1/endpoints/articles.py` — `GET /articles/mine`, `updated` sort
- `app/api/v1/endpoints/authors.py` — `POST /authors/me`
- `app/services/article_service.py` — `list_mine`, `list_owned`, `get_by_id`,
  author self-publish rule
- `app/services/author_service.py` — `ensure_me`
- `app/repositories/article_repository.py` — status filters, `updated` sort,
  bounded recommendation pool
- `app/core/config.py` — Gemini settings + AI rate limits
- `app/core/exceptions.py` — `UpstreamAIError`
- `app/main.py` — OpenAPI tags
- `.env.example` — Gemini placeholders, no key
- `requirements.txt` — optional `google-genai` (the runtime client uses `httpx`)
- `tests/integration/test_docs_and_cors.py` — added new tags
- `tests/integration/test_articles.py`, `test_permissions.py` — author
  self-publish contract
- `tests/integration/test_sessions.py` — cookie-domain-safe test helper

### Frontend — added

- `src/pages/StudioPage.tsx`
- `src/pages/ArticleEditorPage.tsx`
- `src/pages/AdminPage.tsx`
- `src/services/adminService.ts`

### Frontend — modified

- `src/routes/AppRouter.tsx` — studio/admin routes + legacy aliases
- `src/pages/ArticleEditorPage.tsx` — id-based editing, AI assist, review flow
- `src/pages/StudioPage.tsx` — studio list/actions
- `src/pages/AdminPage.tsx` — editorial overview, review queue, accounts, taxonomy
- `src/pages/RecommendedPage.tsx` — server reasons + personalization copy
- `src/pages/HomePage.tsx` — recommendation feed preview
- `src/pages/DashboardPage.tsx` — "My Articles" tab and studio links
- `src/layouts/MainLayout.tsx` — Studio entry point + Admin nav for editors
- `src/services/articleService.ts` — studio, recommendation and AI clients
- `src/hooks/useArticles.ts` — backend recommendation query
- `src/types/index.ts` — studio/recommendation/AI/admin types
- `src/store/useAppStore.ts` — clean reader defaults and storage key
- `src/services/apiClient.ts`, `src/layouts/AuthLayout.tsx` — session/auth fixes

### Repository root

- `PROJECT_AUDIT.md` — original audit (preserved)
- `IMPLEMENTATION_GUIDE.md` — this document
- `README.md` — project overview (sections A–S)
- `.github/workflows/ci.yml` — backend + frontend CI

---

## 13. Known limitations

- **No live Gemini call was made during implementation.** The provider client is
  covered by deterministic fakes; enable a key locally to exercise the real API.
- **No vector search / embeddings.** Recommendations are deterministic rules,
  not semantic similarity. `GEMINI_EMBEDDING_MODEL` is reserved but unused.
- **Views are not tracked.** `views_count` exists but is never incremented, so
  recommendation popularity relies mostly on likes.
- **Author self-publish.** Authors can publish their own articles in this build.
  If a strict editorial gate is required, remove the ownership branch in
  `ArticleService.publish` and update the two tests that assert self-publish.
- **Self-service author activation.** `POST /authors/me` promotes `reader` to
  `author` and links a profile. This is a product decision; admin creation still
  requires the CLI and never happens through public registration.
- **Role changes are CLI-only.** The admin console is read-only for accounts;
  no HTTP endpoint changes a role.
- **No frontend test runner.** TypeScript, ESLint and the production build are
  the automated frontend gates.
- **Rate limiting is per process.** A multi-instance deployment should replace
  the in-memory limiter with Redis behind the same `enforce_rate_limit` signature.
- **Email is still a development adapter** (`file`/`null`); one-time codes are
  exposed only when explicitly enabled outside production.
- **No background jobs.** AI metadata is a synchronous request with a timeout.

---

## 14. Next task

1. Exercise the real Gemini key against a staging database and tune the prompt
   with a small editorial sample.
2. Add reviewer actions beyond publish/archive (request changes) and
   notifications to the review queue.
3. Add view tracking so popularity and recommendations have a second live signal.
4. Add a Redis-backed rate limiter before running more than one API instance.
5. Add frontend component tests for the studio editor, admin console and AI
   suggestion flow.
