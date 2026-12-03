# TechBlog Implementation Guide

This document explains how the AI, embedding and recommendation features are
implemented on top of the existing TechBlog stack. It is intentionally
implementation-focused: what exists, how the layers fit together, how to run it,
and what is deliberately out of scope.

- **Frontend:** React 18 + TypeScript + Vite + Tailwind + React Router + TanStack Query + Zustand + Axios
- **Backend:** FastAPI + Pydantic v2 + SQLAlchemy 2 + Alembic + Psycopg
- **Database:** PostgreSQL (SQLite is supported only for the test suite)
- **Hosted AI provider:** **Groq**, server-side only
- **Local AI:** BGE-M3 embeddings via `sentence-transformers`, stored in pgvector
- **No** background queue, autonomous agent or external embedding API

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

    subgraph AI["AI and retrieval"]
        G["Groq API<br/>chat + JSON metadata"]
        E["Local BGE-M3<br/>sentence-transformers"]
        V["pgvector<br/>article_embeddings"]
    end

    M --> PG[("PostgreSQL")]
    SV -->|"server-side key only"| G
    SV --> E
    E --> V
    V --> PG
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
- The React client never talks to the database and never receives a Groq key.
- Roles come from `users.role`; ownership is derived from the article's author
  profile (`authors.user_id`), never from a request field.

---

## 2. Folder map

```text
backend/
  app/
    api/
      dependencies.py            request-scoped service/user dependencies
      v1/
        router.py                mounts every v1 router
        endpoints/
          articles.py            article CRUD + publishing workflow
          authors.py             author profiles incl. POST /authors/me
          studio.py              studio profile + article listing
          recommendations.py     /users/me/recommendations + /articles/{slug}/related
          ai.py                  /ai/status, /ai/metadata, article chat/summarize/explain
          admin.py               editorial overview + user directory
          ...
    core/
      config.py                  settings incl. Groq + embedding + AI rate limits
      permissions.py             role and ownership rules
      exceptions.py              error envelope incl. UpstreamAIError
      ratelimit.py               sliding-window limiter
      cookies.py / csrf.py       HttpOnly sessions + double-submit CSRF
    models/
      article.py                 articles, categories, tags
      article_embedding.py       article_embeddings (vector 1024)
      ...
    repositories/
      article_embedding_repository.py   vector queries + storage-availability guard
      ...
    schemas/                     Pydantic contracts (camelCase responses)
    services/
      article_service.py         CRUD, workflow, ownership checks
      admin_service.py           read-only editorial overview + user directory
      recommendation_service.py  explainable hybrid recommender
      ai_metadata_service.py     Groq metadata orchestration
      ai_prompts.py              prompt templates
      groq_client.py             bounded OpenAI-compatible Groq client
      article_ai_service.py      article chat, summaries, concept explainer
      ai_service.py              safe readiness/status wrapper
      embedding_service.py       local BGE-M3 encode + idempotent section sync
      admin_bootstrap_service.py development-only admin bootstrap
    cli/
      bootstrap_admin.py         operator command
  migrations/versions/           linear Alembic chain (head c4a8f0d1e632)
  scripts/seed.py                idempotent demo catalogue seed
  tests/                         pytest suite (no live AI calls)

frontend/
  src/
    pages/
      StudioPage.tsx             studio list / review queue
      ArticleEditorPage.tsx      create, edit, AI assist
      AdminPage.tsx              editorial console (overview/review/users/taxonomy)
      RecommendedPage.tsx        server-driven recommendations
      DashboardPage.tsx          reader dashboard + "My Articles"
    services/
      articleService.ts          articles, studio, recommendations, AI
      adminService.ts            admin overview, users, taxonomy writes
    hooks/
      useArticles.ts             TanStack Query wrappers
    routes/AppRouter.tsx         /studio, /studio/new, /studio/:id, /admin (+ aliases)
    types/index.ts               recommendation / studio / AI / admin contracts
```

---

## 3. Database and relationships

The feature set spans eight linear migrations. The AI work added:

| Revision | Change |
| --- | --- |
| `9c1a7f5d2b30` | `CREATE EXTENSION vector` + `article_embeddings` |
| `ab41d7e9c326` | `email_verification_tokens.attempts` |
| `c4a8f0d1e632` | `demo_seed_records` ownership manifest |

Key relationships:

```text
users 1 ── 0..1 authors            (authors.user_id, unique, nullable)
users 1 ── * bookmarks             (bookmarks.user_id)
users 1 ── * likes                 (likes.user_id)
users 1 ── * reading_history       (reading_history.user_id)
users * ── * topics                (user_topics)
users * ── * authors               (author_followers)

categories 1 ── * articles         (articles.category_id, RESTRICT)
authors    1 ── * articles         (articles.author_id, RESTRICT)
articles   * ── * tags             (article_tags)
articles   1 ── * article_embeddings (ON DELETE CASCADE)
```

`article_embeddings` stores one row per article section:

| Column | Type | Notes |
| --- | --- | --- |
| `id` | uuid | primary key |
| `article_id` | uuid | FK → `articles.id`, cascade |
| `section_id` | varchar(100) | section identifier |
| `model_name` | varchar(200) | e.g. `BAAI/bge-m3` |
| `content_hash` | varchar(64) | SHA-256 of the embedded text |
| `embedding` | `vector(1024)` | pgvector column |
| `generated_at` | timestamptz | server default `now()` |

Unique constraint: `(article_id, section_id)`. Index:
`ix_article_embeddings_article_id`.

Article workflow:

```text
draft ──submit-review──▶ in_review ──publish──▶ published ──archive──▶ archived
```

- Authors may create and edit their own articles.
- Authors may publish their own articles in this build; editors/admins may
  publish or archive any article.
- A reader has no author profile until `POST /authors/me` links one.

---

## 4. Authentication and authorization

The session model is unchanged:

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
| `POST` | `/api/v1/articles/{id}/publish` | Publish (also refreshes embeddings) |
| `POST` | `/api/v1/articles/{id}/archive` | Archive (removes vectors) |
| `DELETE` | `/api/v1/articles/{id}` | Delete a draft or archive a published article |
| `GET` | `/api/v1/articles/mine` | Caller's articles; editors/admins see all, filterable by `status` |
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

Endpoints:

- `GET /api/v1/users/me/recommendations?page=1&pageSize=12`
- `GET /api/v1/articles/{slug}/related`

Both are anonymous-friendly: guests receive a fallback instead of `401`.

### Signals

Read from existing tables, bounded per request:

- followed topics (`user_topics`)
- followed authors (`author_followers`)
- likes (`likes`)
- bookmarks (`bookmarks`)
- reading history (`reading_history`)
- section vectors (`article_embeddings`, when available)

### Scoring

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
| Semantic similarity (cosine, averaged reader vector) | up to `+10` |

Rules:

- Only published articles are scored.
- The pool is the newest 400 published articles, so latency is bounded.
- Ties are broken by the pool order (newest first); no randomness.
- Each item returns `score`, human-readable `reasons`, and stable `reasonCodes`.
- `personalized: false` for guests or accounts with no signals.
- Response includes live signal counts so the UI can explain the feed.
- Pagination is standard: `items`, `total`, `page`, `pageSize`, `totalPages`.
- Semantic retrieval is wrapped in a guard: if the table/extension is missing,
  the deterministic path is used and the request still returns `200`.

The frontend does not rank articles client-side in API mode; it displays the
server's reasons.

---

## 7. Groq integration

### Configuration (server only)

`backend/.env` (never commit a real key):

```dotenv
GROQ_API_KEY=
GROQ_API_BASE_URL=https://api.groq.com/openai/v1
GROQ_MODEL=openai/gpt-oss-20b
GROQ_MAX_TOKENS=2048
GROQ_REASONING_EFFORT=low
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

### Client behaviour

`app/services/groq_client.py` is a small OpenAI-compatible client:

- `POST {base}/chat/completions` with `Authorization: Bearer …`.
- One bounded retry for timeouts, transport errors and `5xx`.
- `429` maps to `RateLimitError` with `Retry-After`.
- `response_format: {"type": "json_object"}` for metadata.
- `reasoning_effort` is sent only for `gpt-oss` models.
- If Groq returns `json_validate_failed` (a reasoning model exhausted its token
  budget before emitting JSON), the client retries once without
  `response_format`; the prompt still asks for JSON and the parser tolerates
  fenced output.

### Endpoints

| Method | Path | Auth | Notes |
| --- | --- | --- | --- |
| `GET` | `/api/v1/ai/status` | public | Readiness; never the key |
| `GET` | `/api/v1/ai/embeddings/status` | editor/admin | Published vs embedded article counts |
| `POST` | `/api/v1/ai/metadata` | author/editor/admin | Validated suggestions, never persisted |
| `POST` | `/api/v1/ai/articles/{slug}/chat` | optional | Grounded Q&A with history |
| `POST` | `/api/v1/ai/articles/{slug}/summarize` | optional | `short`, `key-takeaways`, `important-concepts` |
| `POST` | `/api/v1/ai/articles/{slug}/explain` | optional | `beginner` or `technical` |

### Request / response (metadata)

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

- **Key:** backend only, sent as an `Authorization` header, never in a query
  string or response.
- **Size:** request model caps content at 20,000 characters; the service checks
  the configured ceiling again.
- **Timeout:** every provider call has `GROQ_TIMEOUT_SECONDS`.
- **Validation:** the model must return a JSON object; fenced code is stripped,
  the shape is validated, and unusable output is rejected.
- **Vocabulary mapping:** suggested tags are mapped onto existing tag rows;
  unknown tags are dropped. Category suggestions must match an existing slug.
  This mirrors the article endpoint, which rejects unknown taxonomy.
- **Reading time:** accepted only when it is a plausible integer; otherwise it is
  estimated at ~220 words/minute.
- **Provider errors:** timeouts/unreachable → `502 AI_TIMEOUT` / `AI_UNAVAILABLE`;
  provider 429 → `429 AI_QUOTA_EXCEEDED` with `Retry-After`; malformed/empty
  output → `502 AI_INVALID_RESPONSE` / `AI_EMPTY_RESPONSE`.
- **Rate limit:** per-account sliding window (default 10 requests / 5 minutes)
  on top of the provider quota.
- **No persistence / no publish:** the metadata endpoint returns suggestions
  only. The editor applies them locally and saves through
  `PATCH /articles/{id}`.

### Test seam

`AiMetadataService` accepts any object with
`generate_json(system_instruction, prompt)`; `ArticleAiService` accepts any object
with `generate_text(...)`. Tests inject a deterministic fake, so the suite never
calls Groq and never needs a key.

---

## 8. Local embeddings and pgvector

### Generation

`app/services/embedding_service.py`:

- Loads one `SentenceTransformer` per process (`lru_cache`), device `auto` →
  CUDA when available, else CPU.
- Encodes section text with `normalize_embeddings=True`.
- Verifies the model dimension matches `EMBEDDING_DIMENSION` (1024).
- Builds bounded section text from the title, subtitle, excerpt, category, tags
  and section body (6,000 characters per section), excluding code blocks.

### Synchronisation

`ArticleEmbeddingService.refresh_article`:

1. If storage is unavailable, log one warning and return `False`.
2. If the article is not published or embeddings are disabled, delete its rows.
3. Hash each section; only changed sections are re-embedded.
4. Upsert changed vectors, delete rows for removed sections, commit.
5. Any failure rolls back and never blocks the publish/update request.

`ArticleEmbeddingRepository` exposes `for_articles`, `semantic_scores` and
`nearest_for_article`; every method short-circuits when
`vector_storage_available(db)` is false (`SELECT to_regclass('public.article_embeddings')`).

### Installing the extension

See the README section
[Local embeddings and pgvector](../README.md#j-local-embeddings-and-pgvector) for
the verified Windows binary, SHA-256, the elevated copy steps, the PostgreSQL 18
`extension_control_path` alternative, and the Docker image.

After installation:

```powershell
cd backend
.\TechBlog\Scripts\python.exe -m alembic upgrade head
```

---

## 9. API endpoint summary added/changed

| Method | Path | Auth | Notes |
| --- | --- | --- | --- |
| `POST` | `/api/v1/authors/me` | any signed-in user | Idempotent author profile + reader→author promotion |
| `GET` | `/api/v1/articles/mine` | signed-in writer | Caller's articles, all statuses; editors see all |
| `GET` | `/api/v1/studio/me` | signed-in | Studio capability flags |
| `GET` | `/api/v1/studio/articles` | signed-in | Owner rows; editors see all |
| `GET` | `/api/v1/studio/articles/{id}` | signed-in | Preview-safe detail |
| `GET` | `/api/v1/users/me/recommendations` | optional | Personalized or guest fallback |
| `GET` | `/api/v1/articles/{slug}/related` | optional | Semantic or deterministic related articles |
| `GET` | `/api/v1/ai/status` | public | Safe readiness probe |
| `GET` | `/api/v1/ai/embeddings/status` | editor/admin | Backfill counts |
| `POST` | `/api/v1/ai/metadata` | author/editor/admin | Groq suggestions, never persisted |
| `POST` | `/api/v1/ai/articles/{slug}/chat` | optional | Grounded Q&A |
| `POST` | `/api/v1/ai/articles/{slug}/summarize` | optional | Summary |
| `POST` | `/api/v1/ai/articles/{slug}/explain` | optional | Concept explainer |
| `GET` | `/api/v1/admin/overview` | editor/admin | Publication counts, review preview, new accounts |
| `GET` | `/api/v1/admin/users` | editor/admin | Paginated, sanitised account directory |

Error envelope is unchanged:

```json
{ "error": { "code": "…", "message": "…", "details": {} }, "message": "…" }
```

---

## 10. Editorial administration

The `/admin` console is a thin, read-mostly surface over existing layers.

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

## 11. Running locally

### Backend

```powershell
cd backend
.\TechBlog\Scripts\python.exe -m pip install -r requirements.txt
.\TechBlog\Scripts\python.exe -m alembic upgrade head
.\TechBlog\Scripts\python.exe -m uvicorn app.main:app --reload
```

Apply migrations before first use. Seed demo content (idempotent, never deletes
user data):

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

### Enabling Groq

1. Put a real key in `backend/.env` as `GROQ_API_KEY`.
2. Restart the backend.
3. Confirm `GET /api/v1/ai/status` returns `configured: true` and
   `provider: "groq"`.
4. Open `/studio`, write a section, and use **Suggest Metadata**.

Never commit `backend/.env` or paste a key into the frontend.

### Enabling semantic retrieval

1. Install pgvector (see the README).
2. Run `alembic upgrade head`.
3. Publish or update an article to generate its section vectors.
4. Confirm `GET /api/v1/ai/embeddings/status` as an editor.

---

## 12. Testing

```powershell
cd backend
.\TechBlog\Scripts\python.exe -m pytest -q
```

Current result: **311 passed**. The suite includes:

- article CRUD, ownership and publishing workflow
- cookie sessions, refresh rotation and reuse detection
- admin bootstrap creation/promotion and production refusal
- admin overview/user directory role gates, counts and credential omission
- studio listing/visibility (owner vs editor vs foreign drafts)
- recommendation scoring, followed-author reasons, guest fallback, drafts excluded
- embedding storage guards and deterministic fallbacks
- Groq prompt/response validation, malformed JSON, oversized input, role checks,
  per-account rate limiting, JSON-mode fallback and status secrecy
- OpenAPI tags/summaries and CORS

Frontend checks:

```powershell
cd frontend
npm run lint
npm run build
```

Both pass. There is no frontend unit-test runner in this repository.

---

## 13. Out of scope

- Background job queue or asynchronous AI processing.
- Autonomous publishing or automatic application of AI suggestions.
- External embedding APIs; embeddings are local only.
- Multi-instance rate limiting (the current limiter is per process).
- Role management over HTTP (CLI only).
- Frontend unit/component tests.
