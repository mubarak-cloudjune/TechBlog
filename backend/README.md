# Tech Blog API

FastAPI backend for the Tech Blog reading platform.

- **Phase 1** — modular foundation: versioned API, the original article CRUD,
  health probes, centralized errors, structured logging and Alembic migrations.
- **Phase 2** — secure authentication: HttpOnly cookie sessions, refresh-token
  rotation with reuse detection, CSRF protection, email verification, password
  reset, profile and session management.
- **Phase 3** — publishing: JSONB articles, separate author profiles, categories
  and tags, the draft/review/publish/archive workflow, PostgreSQL full-text
  search, featured and trending discovery, and the React integration.
- **Phase 4** — reader interactions: bookmarks, likes with a transactional
  counter, reading history and progress, persistent topic interests, author
  following, and an authenticated reader dashboard.
- **AI recommendations** — Groq-assisted article tools, local BGE-M3 section
  embeddings, and explainable hybrid recommendation ranking.

## Layout

```
backend/
├── app/
│   ├── main.py              # app factory: middleware, routers, handlers
│   ├── core/                # config, security, permissions, exceptions, logging
│   ├── database/            # engine, declarative base, session dependency
│   ├── models/              # SQLAlchemy 2.x entities
│   ├── schemas/             # Pydantic v2 contracts
│   ├── repositories/        # SQLAlchemy queries (no commits)
│   ├── services/            # business rules + transaction boundaries
│   └── api/                 # routers and endpoints (/api/v1)
├── migrations/              # Alembic environment + versions
├── tests/                   # unit + integration suites
├── alembic.ini
├── requirements.txt
└── .env.example
```

Dependency direction is one-way:
`api → services → repositories → models → database`, with `core` available to all.

## Setup

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # then edit DATABASE_URL and SECRET_KEY
```

## Database

Create the database first, then apply migrations:

```bash
createdb aether_journal                  # or: psql -c "CREATE DATABASE aether_journal"

alembic upgrade head                     # apply everything
alembic downgrade -1                     # step back one revision
alembic revision --autogenerate -m "add x"   # after changing models
```

`alembic.ini` contains no URL: `migrations/env.py` reads it from `DATABASE_URL`.

### Existing databases (upgrade path)

The previous version created tables with `create_all()`, so a database may
already contain `users` / `posts` **and user data** but no `alembic_version`.
The initial revision matches that schema exactly, so mark it as applied once and
never run it against that database:

```bash
alembic stamp b2add18c37c3
```

Then apply the Phase 2 revision normally (`alembic upgrade head`). The Phase 2
migration is written to run on a populated database: it converts `users.id` to
UUID, repoints `posts.author_id`, backfills `users.name` from `username`, and no
row is deleted. `alembic check` should report no pending operations afterwards.

For a fresh database use `alembic upgrade head` instead. Never run the *initial*
revision against a pre-existing populated database, and never downgrade a
database that holds real user data (the Phase 2 downgrade keeps every row but
cannot restore the original integer ids).

## Run

```bash
cd backend
uvicorn app.main:app --reload
```

- Swagger UI: <http://127.0.0.1:8000/docs>
- ReDoc: <http://127.0.0.1:8000/redoc>
- OpenAPI JSON: <http://127.0.0.1:8000/openapi.json>
- Liveness: `GET /health`
- Readiness (checks PostgreSQL): `GET /health/ready`

## Tests

```bash
cd backend
pytest -q
```

Tests run against an isolated, temporary SQLite database that is created and
deleted by `tests/conftest.py` (never production data, never a real mailbox).
`DATABASE_URL` is overridden there, so the suite needs no running PostgreSQL.

## Authentication (Phase 2)

Tokens never appear in a response body, `localStorage` or `sessionStorage`.

| Item | Value |
|---|---|
| Access token | HS256 JWT, `typ=access`, `sub=<user uuid>`, 15 minutes |
| Refresh token | opaque 384-bit random value, 7 days, SHA-256 hash stored |
| Access cookie | `aether_access_token`, HttpOnly, path `/`, SameSite=Lax |
| Refresh cookie | `aether_refresh_token`, HttpOnly, path `/api/v1/auth` |
| CSRF cookie | `aether_csrf_token`, readable by the SPA, path `/` |
| Password hashing | Argon2 (`pwdlib`) |
| Rotation | every refresh revokes the old row and issues a new one |
| Reuse detection | a revoked token being presented revokes every session for that user |
| Password reset | revokes every session |

### Browser flow

1. `GET /api/v1/auth/csrf` → sets `aether_csrf_token` and returns it.
2. `POST /api/v1/auth/signup` or `POST /api/v1/auth/signin` → sets the two
   HttpOnly cookies and returns the sanitized profile.
3. Every unsafe request (POST/PUT/PATCH/DELETE) echoes the cookie in the
   `X-CSRF-Token` header.
4. On a 401 from an ordinary endpoint, `POST /api/v1/auth/refresh` rotates the
   session and the request is retried once (the SPA does this in `apiClient.ts`).

### CSRF

Two layers, both required for cookie sessions:

- **Origin check** — an `Origin` header that is not in the allowed list is
  rejected with `403 CSRF_ORIGIN_REJECTED`.
- **Double submit** — the `X-CSRF-Token` header must equal the
  `aether_csrf_token` cookie, else `403 CSRF_TOKEN_MISSING` /
  `CSRF_TOKEN_INVALID`.

Bearer-token requests are exempt: they carry no ambient credential, so there is
nothing for a third-party page to forge.

### Development email adapter

`EMAIL_BACKEND=file` (the default) writes every message to
`backend/.devmail/outbox.jsonl`:

```json
{"createdAt": "...", "to": "sameen@example.com", "subject": "Verify your Tech Blog email address", "code": "482910", "expiresInMinutes": 1440}
```

Read it to get the verification code or the password-reset OTP. With
`EXPOSE_DEV_CODES=true` (development only) the same code is also returned as
`devCode` in the signup / resend / forgot-password responses, which is what the
React UI uses. Codes are never written to the application log, and `devCode` is
forced to `null` in staging and production.

To use a real provider, implement `EmailSender.send_code()` in
`app/services/email_service.py` and return it from `get_email_sender()`; no other
module needs to change.

## Authentication endpoints

| Method | Path | Notes |
|---|---|---|
| GET | `/api/v1/auth/csrf` | issue a CSRF token |
| POST | `/api/v1/auth/signup` | create a `reader`, send verification code, sign in |
| POST | `/api/v1/auth/signin` | credentials → cookie session |
| POST | `/api/v1/auth/refresh` | rotate refresh token |
| GET | `/api/v1/auth/me` | current profile (cookie or bearer) |
| POST | `/api/v1/auth/logout` | revoke this session, clear cookies |
| POST | `/api/v1/auth/logout-all` | revoke every session |
| POST | `/api/v1/auth/verify-email` | consume the emailed code |
| POST | `/api/v1/auth/resend-verification` | authenticated; new code |
| POST | `/api/v1/auth/forgot-password` | generic response, OTP by email |
| POST | `/api/v1/auth/verify-reset-otp` | OTP → short-lived `resetToken` |
| POST | `/api/v1/auth/reset-password` | new password, all sessions revoked |
| GET | `/api/v1/users/me` | own profile |
| PATCH | `/api/v1/users/me` | `name`, `username`, `bio` only |
| GET | `/api/v1/users/me/sessions` | active devices (metadata only) |
| DELETE | `/api/v1/users/me/sessions/{id}` | revoke one device |

## Content platform (Phase 3)

### Schema

| Table | Purpose |
|---|---|
| `articles` | `sections` as **JSONB**, `status`, counters, `published_at`, `search_vector` |
| `authors` | profile separate from `users`; optional unique `user_id` (a profile may exist with no login) |
| `categories` | ten canonical disciplines, seeded by the migration |
| `tags` / `article_tags` | tags and the many-to-many link (composite primary key) |

Deletion behaviour is deliberate: `articles.category_id` / `articles.author_id`
are `RESTRICT` (a category or author with articles cannot be deleted, so
published content is never removed as a side effect); `article_tags` rows cascade
with either side; a deleted user leaves its author profile orphaned instead of
erasing it (`SET NULL`).

Indexes: `(status, published_at)`, `(category_id, published_at)`,
`(author_id, published_at)`, `views_count`, plus a GIN index on
`search_vector`.

### Roles

Roles live on `users.role` and are always read from the database.

| Role | Can |
|---|---|
| `reader` | read published content |
| `author` | create/edit **own** articles (needs an author profile; self-service onboarding via `POST /authors`) |
| `editor` / `admin` | everything above, plus publish, archive, feature, and manage categories/tags |

### Publishing workflow

```
draft ──submit-review──▶ in_review ──publish──▶ published ──archive──▶ archived
```

`status` is rejected (422) in `POST /articles` beyond `draft`/`in_review`, and in
`PATCH /articles/{id}` entirely. Transitions have their own endpoints under the
**Publishing** tag. Only `published` rows appear in public discovery; drafts 404
for everyone except editors and the owning author. `DELETE /articles/{id}`
archives published/in-review work and hard-deletes drafts.

The authenticated authoring list is `GET /articles/mine`: authors see their own
articles in every status, while editors/admins see the complete editorial queue.

### Search, featured and trending

* Search uses PostgreSQL FTS: `websearch_to_tsquery('english', :q)` against
  `articles.search_vector`, maintained by a `plpgsql` trigger over
  `title`/`subtitle`/`excerpt` with weights A/B/C. Tag names are matched too. The
  SQLite test database falls back to `ILIKE`.
* `GET /articles/featured` returns published articles with `is_featured`.
* `GET /articles/trending` orders by `views_count + 5 * likes_count` descending,
  tie-broken by `published_at` descending, and stamps a 1-based `trendingRank`.
  `trendingDelta` stays `null`: there is no historical snapshot to compare.

`tone`, `coverIllustration` and `shortName` are **derived** presentation values
(`app/core/taxonomy.py`), not stored columns, so the database keeps exactly the
agreed schema.

### Migrating the old posts

`d4a7c1e9f2b8` converts every `posts` row into a published article:

* one author profile per distinct legacy author account (linked to the user);
* `articles.id = md5('post:<id>')::uuid`, so the mapping is deterministic and
  reproducible;
* `content` split on blank lines into a valid `sections` array
  (`section-1`, `heading: "Introduction"`);
* duplicate titles get `-<post id>` appended to the slug;
* `published_at` keeps the post's `created_at`; counters start at 0.

The migration aborts if any post is left unmigrated, and the legacy `posts`
table and endpoints are kept. Downgrade drops only the Phase 3 objects.

### Frontend

The React app (`~/Downloads/aether-journal`) switches to these endpoints with
`VITE_DATA_MODE=api` and `VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1`.
Recommendations, newsletter and contact stay on mock data (later phases).

## Reader interactions (Phase 4)

### Schema

| Table | Key constraints |
|---|---|
| `bookmarks` | unique `(user_id, article_id)`, indexes on both sides and `(user_id, created_at)` |
| `likes` | unique `(user_id, article_id)`, indexes on both sides and `(user_id, created_at)` |
| `reading_history` | unique `(user_id, article_id)`, CHECK `progress_percent BETWEEN 0 AND 100`, index `(user_id, last_read_at)` |
| `topics` | unique `slug` and `name`; twelve curated rows seeded by the migration |
| `user_topics` | composite primary key `(user_id, topic_id)` |
| `author_followers` | composite primary key `(user_id, author_id)`, index on `author_id` |

Every user/article link is `ON DELETE CASCADE` (an account or an article takes
its interactions with it). All writes are scoped to the authenticated caller;
no endpoint accepts a user id.

### Endpoints

| Method | Path | Notes |
|---|---|---|
| POST/DELETE | `/api/v1/articles/{id}/bookmark` | idempotent; 404 for an invisible article |
| GET | `/api/v1/users/me/bookmarks` | paginated `Article` page, newest first |
| POST/DELETE | `/api/v1/articles/{id}/like` | returns `liked` + recomputed `likesCount` |
| GET | `/api/v1/articles/{id}/like-status` | public count; `liked` only for its owner |
| GET | `/api/v1/users/me/likes` | read side of the like model |
| PUT | `/api/v1/users/me/reading-history/{article_id}` | upsert `progressPercent`/`completed` |
| GET/DELETE | `/api/v1/users/me/reading-history` | paginated entries / clear all |
| GET | `/api/v1/topics` | curated catalogue |
| GET/PUT | `/api/v1/users/me/topics` | replace selection (`topicSlugs` or `topicIds`) |
| POST/DELETE | `/api/v1/users/me/topics/{topic_id}` | follow/unfollow one topic |
| POST/DELETE | `/api/v1/authors/{id}/follow` | returns derived `followersCount` |
| GET | `/api/v1/authors/{id}/follow-status` | public count; `following` for its owner |
| GET | `/api/v1/users/me/followed-authors` | public author profiles |
| GET | `/api/v1/users/me/dashboard` | live counts + capped lists |

### Consistency rules

* `articles.likes_count` is a cache of the `likes` table. A like/unlike locks the
  article row (`SELECT ... FOR UPDATE`), inserts/deletes, recounts the table and
  writes the counter in one transaction, so concurrent requests cannot drift it.
  Clients cannot set it: `PATCH /articles/{id}` rejects `likesCount` with 422.
  The migration reconciles existing counters from the (empty) table.
* Inserts use `ON CONFLICT DO NOTHING` on the unique keys, making duplicate
  bookmarks/likes/follows safe at the database level, not just in the service.
* Reading progress is an upsert on `(user_id, article_id)`. It is monotonic (a
  lower report never reduces stored progress) and `completed` is sticky;
  reaching 100% completes the article.
* `PUT /users/me/topics` deletes and re-inserts in one transaction; unknown ids
  or slugs return 422 `UNKNOWN_TOPICS` and leave the old selection untouched.
* `followersCount` is a correlated count over `author_followers`, never stored.

### Migration

`e5b8d2f4a1c6` adds the six tables, their indexes and constraints, and seeds the
twelve topics with deterministic UUIDv5 ids (`uuid5(NAMESPACE_URL,
"aether:topic:<slug>")`, `ON CONFLICT (slug) DO NOTHING`). It alters no existing
column; downgrade drops only the Phase 4 tables.

```bash
cd backend
alembic upgrade head
alembic downgrade d4a7c1e9f2b8   # rollback; drops only the reader tables
```

## BGE-M3 recommendation demo

The local demo seeder creates 100 editorially written technical articles across
10 categories, 10 clearly named demo authors, 10 distinct reader profiles, and
reader interactions. Article titles remain natural; demo records are identified
by their `demo-bge-` slugs and demo author labels. Accounts use
`demo.*@example.invalid` and share the demo-only password `DemoOnly-2026!`.
Do not use these accounts outside a local demonstration.

The commands require `ENVIRONMENT=development`, PostgreSQL with pgvector,
`EMBEDDING_ENABLED=true`, and `BAAI/bge-m3` with 1024 dimensions. They refuse to
run in staging or production. The first seed downloads the model if it is not
already in the Hugging Face cache.

```bash
# From the repository root, using the Docker Compose backend:
docker compose exec backend python -m app.cli.seed_bge_demo seed --confirm
docker compose exec backend python -m app.cli.seed_bge_demo evaluate
docker compose exec backend python -m app.cli.seed_bge_demo cleanup --confirm

# Or from a configured local backend virtual environment:
cd backend
python -m app.cli.seed_bge_demo seed --confirm
python -m app.cli.seed_bge_demo evaluate
python -m app.cli.seed_bge_demo cleanup --confirm
```

Seeding is idempotent and uses an ownership manifest; it refuses to adopt
pre-existing records that collide with demo identifiers. Cleanup only targets
manifest-owned records and stops if non-demo users have interacted with demo
content, or demo accounts have interacted with non-demo content. Categories and
tags that have become shared with non-demo articles are retained.

The evaluator reports three reader profiles' top-ten hybrid ranking,
per-article cosine similarity, and a popularity-only baseline (`views + 5 ×
likes`), along with interest-category precision at ten. The baseline is for
comparison only; regular API behavior is unchanged.

### Frontend

The React app uses `src/services/readerService.ts` and `src/hooks/useReader.ts`:
TanStack Query for server lists, the persisted Zustand store for optimistic UI,
reconciliation on load, and rollback plus an error banner when a mutation fails.
Signed-out visitors keep the original local-only behaviour; a signed-in session
is hydrated from the backend once and then kept in sync.

## API compatibility

| Purpose | Canonical | Legacy (kept, undocumented) |
|---|---|---|
| Register (bearer era) | `POST /api/v1/auth/register` | `POST /register` |
| Login (bearer era) | `POST /api/v1/auth/login` | `POST /login` |
| Current user | `GET /api/v1/users/me` | `GET /users/me` |
| List posts | `GET /api/v1/posts` | `GET /posts` |
| Create post | `POST /api/v1/posts` | `POST /posts` |
| Read post | `GET /api/v1/posts/{id}` | `GET /posts/{id}` |
| Update post | `PUT /api/v1/posts/{id}` | `PUT /posts/{id}` |
| Delete post | `DELETE /api/v1/posts/{id}` | `DELETE /posts/{id}` |

Errors are returned in a single envelope:

```json
{"error": {"code": "RESOURCE_NOT_FOUND", "message": "Post not found"}, "message": "Post not found"}
```

The top-level `message` mirrors `error.message` for the existing React client.
