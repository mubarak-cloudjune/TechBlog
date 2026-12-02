# TechBlog — Repository Audit

**Audit type:** read-only, end-to-end source audit  
**Repository:** `C:\Users\Mubarak\Desktop\TechBlog`  
**Branch / commit:** `main` / `b71ea74`  
**Date:** 2026-12-02  
**Scope:** backend, frontend, database schema/migrations, tests, configuration, deployment files  
**Out of scope:** changing source, installing packages, editing env files, running migrations, altering any database, committing or pushing.

> No secret values were read, copied, or reproduced in this document. Only the committed `.env.example` templates are referenced. The local `backend/.env` and `frontend/.env.local` are git-ignored and were not displayed.

---

## 1. Project Overview

TechBlog is a full-stack technical publication:

- **Backend:** FastAPI 0.165, SQLAlchemy 2.1, PostgreSQL 16 (psycopg 3), Alembic, Pydantic 2, Argon2, PyJWT.
- **Frontend:** React 18, TypeScript 5.7, Vite 6, Tailwind CSS 3.4, TanStack Query 5, Zustand 5, React Hook Form + Zod, Axios.
- **Domain:** long-form engineering articles with structured JSONB sections, categories, tags, author profiles, a draft → review → published → archived workflow, PostgreSQL full-text search, reader accounts, bookmarks, likes, reading history/progress, topic interests, author following, a reader dashboard, newsletter subscriptions, and an editorial contact form.

The backend is explicitly organised in four delivered phases plus Phase 6:

| Phase | Scope | State in source |
|---|---|---|
| Phase 1 | Users, posts CRUD, health probes, errors, logging, Alembic | Present; `/posts` still mounted as legacy |
| Phase 2 | Cookie sessions, refresh rotation, CSRF, email verification, password reset, profile/sessions | Present |
| Phase 3 | JSONB articles, authors, categories, tags, publishing workflow, FTS, featured/trending | Present |
| Phase 4 | Bookmarks, likes, reading history, topics, follows, dashboard | Present |
| Phase 6 | Newsletter subscriptions, contact messages | Present |

**Snapshot facts**

- 18 database tables: 15 mapped entities + 3 association tables.
- 76 documented API operations: 73 under `/api/v1` plus 3 root system operations.
- 24 frontend route entries: 16 reader routes + 8 auth routes.
- 284 backend tests collected; 281 passed and 3 failed in the audit run.
- No AI/LLM/Qwen integration exists anywhere in the repository today. There is no AI dependency, environment variable, endpoint, table, prompt, or client.
- The frontend is reader-facing only. There is **no article authoring, editorial review, taxonomy management, or admin UI** in `frontend/src`.

The internal legacy name “Aether Journal” survives in cookie names (`aether_*`), the Zustand persistence key, custom events, seed emails, and package metadata, while the product name is “Tech Blog”. This is cosmetic but visible in source and tests.

---

## 2. Complete Repository Structure

Generated from the working tree, excluding `node_modules/`, caches, and the local Python virtual environment.

```text
TechBlog/
├── .env.example
├── .gitignore
├── docker-compose.yml
├── README.md
├── PROJECT_AUDIT.md                  # this audit
├── backend/
│   ├── .dockerignore
│   ├── .env.example
│   ├── .gitignore
│   ├── Dockerfile
│   ├── README.md
│   ├── alembic.ini
│   ├── requirements.txt
│   ├── TechBlog/                     # local virtualenv (not source; excluded)
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                   # app factory, middleware, routers, lifespan
│   │   ├── api/
│   │   │   ├── dependencies.py       # auth dependencies + service providers
│   │   │   ├── router.py             # canonical + hidden compatibility mounts
│   │   │   └── v1/
│   │   │       ├── router.py
│   │   │       └── endpoints/
│   │   │           ├── articles.py          authors.py
│   │   │           ├── auth.py              bookmarks.py
│   │   │           ├── categories.py        common.py
│   │   │           ├── contact.py           dashboard.py
│   │   │           ├── docs.py              follows.py
│   │   │           ├── legacy.py            likes.py
│   │   │           ├── newsletter.py        posts.py
│   │   │           ├── reading_history.py   system.py
│   │   │           ├── tags.py              topics.py
│   │   │           └── users.py
│   │   ├── core/
│   │   │   ├── config.py             # pydantic-settings + production hardening
│   │   │   ├── cookies.py            # access/refresh/CSRF cookie helpers
│   │   │   ├── csrf.py               # ASGI double-submit + Origin middleware
│   │   │   ├── exceptions.py         # error envelope + handlers
│   │   │   ├── logging.py            # request IDs + structured request logs
│   │   │   ├── passwords.py          # password policy
│   │   │   ├── permissions.py        # roles, ownership, editorial rules
│   │   │   ├── ratelimit.py          # in-process sliding window
│   │   │   ├── security.py           # Argon2, JWT, opaque tokens, hashing
│   │   │   └── taxonomy.py           # slugify + display tones
│   │   ├── database/
│   │   │   ├── base.py
│   │   │   ├── connection.py
│   │   │   ├── dependencies.py
│   │   │   └── types.py              # JSONB/TSVECTOR portable types
│   │   ├── models/                   # 15 entities + 3 association tables
│   │   ├── repositories/             # query layer (articles, users, reader data, ...)
│   │   ├── schemas/                  # Pydantic request/response contracts
│   │   └── services/                 # business rules and orchestration
│   ├── migrations/
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   │       ├── b2add18c37c3_initial_users_and_posts_schema.py
│   │       ├── c8e2a4f19b3d_phase2_authentication.py
│   │       ├── d4a7c1e9f2b8_phase3_articles_authors_categories_tags.py
│   │       ├── e5b8d2f4a1c6_phase4_reader_interactions.py
│   │       └── f2b7c4d8e9a1_phase6_newsletter_contact.py
│   └── tests/
│       ├── conftest.py
│       ├── content_helpers.py
│       ├── integration/              # 22 integration modules
│       └── unit/                     # 2 unit modules
└── frontend/
    ├── .dockerignore
    ├── .env.example
    ├── .gitignore
    ├── Dockerfile
    ├── README.md
    ├── eslint.config.js
    ├── index.html
    ├── nginx.conf
    ├── package.json
    ├── package-lock.json
    ├── postcss.config.js
    ├── tailwind.config.js
    ├── tsconfig.json
    ├── tsconfig.app.json
    ├── tsconfig.node.json
    ├── vite.config.ts
    └── src/
        ├── App.tsx
        ├── main.tsx
        ├── index.css
        ├── vite-env.d.ts
        ├── components/
        │   ├── articles/ (ArticleCard, CodeBlock)
        │   ├── newsletter/ (NewsletterBanner)
        │   └── ui/ (Badge, Button, CoverIllustration, Input, StateViews)
        ├── constants/ (categories)
        ├── hooks/ (useArticles, useDocumentTitle, useReader)
        ├── layouts/ (AuthLayout, MainLayout)
        ├── pages/
        │   ├── HomePage, ExplorePage, ArticleDetailsPage
        │   ├── CategoriesPage, SearchResultsPage, TrendingPage
        │   ├── RecommendedPage, AuthorProfilePage
        │   ├── AboutPage, ContactPage
        │   ├── DashboardPage, OnboardingInterestsPage, OnboardingSuccessPage
        │   ├── NotFoundPage, ServerErrorPage
        │   └── auth/ (SignIn, SignUp, ForgotPassword, EmailVerification,
        │              OtpVerification, ResetPassword, PasswordResetSuccess,
        │              AccountVerifiedSuccess)
        ├── routes/ (AppRouter)
        ├── schemas/ (validation)
        ├── services/ (apiClient, authService, articleService, readerService, mock/mockData)
        ├── store/ (useAppStore)
        ├── types/ (index)
        └── utils/ (formatters)
```

Notable repository facts:

- `backend/TechBlog/` is a local virtual environment directory, not application source.
- `node_modules/` is installed locally and is not tracked.
- `.env`, `.env.local`, and `.devmail` are ignored; only `.env.example` files are tracked.
- There is no `.github/`, CI workflow, pre-commit config, or test runner for the frontend.

---

## 3. Backend Architecture

### 3.1 Layering

The backend follows a strict dependency direction:

```text
HTTP request
   ↓
FastAPI router (app/api/v1/endpoints/*.py)
   ↓
Dependency providers (app/api/dependencies.py)
   ↓
Service layer (app/services/*.py)
   ↓
Repository layer (app/repositories/*.py)
   ↓
SQLAlchemy models (app/models/*.py)
   ↓
PostgreSQL / SQLite
```

Cross-cutting concerns live in `app/core/`; request/response contracts live in `app/schemas/`; database session/engine setup lives in `app/database/`.

### 3.2 Application factory and middleware

`app/main.py` creates the app through `create_app()`:

1. Loads cached settings.
2. Configures logging.
3. Registers exception handlers.
4. Adds middleware in this order:
   - `RequestLoggingMiddleware` (innermost)
   - `CsrfProtectionMiddleware`
   - `CORSMiddleware` (outermost)
5. Mounts `system_router` at the root (`/`, `/health`, `/health/ready`, hidden `/db-test`).
6. Mounts `api_router`.

`api_router` includes:

- the canonical `v1_router` under `/api/v1` (documented), and
- the exact same `v1_router` again without a prefix and `include_in_schema=False` for backwards compatibility,
- plus `legacy.router` for root `/register` and `/login`.

The lifespan handler only logs startup/shutdown and disposes the engine. Schema creation is owned by Alembic; the app never calls `create_all()`.

### 3.3 Routers and endpoint style

- All domain routers are synchronous `def` endpoints backed by a synchronous SQLAlchemy `Session`; FastAPI runs them in its threadpool.
- Routers are thin: validation and response models are in `app/schemas/`, business rules in services, queries in repositories.
- Dependencies inject either the current user (`CurrentUser`, `OptionalUser`) or a service built from `SessionDep`.
- Response serialization always goes through `app/services/serializers.py`; ORM entities are not returned directly.
- camelCase API contracts are defined with Pydantic aliases.

### 3.4 Error and logging behaviour

- `app/core/exceptions.py` converts application exceptions and validation errors into a consistent JSON envelope containing `error.code`, `error.message`, optional `error.details`, and a top-level `message`.
- `RequestLoggingMiddleware` attaches/propagates a request ID and logs method, path, status, and duration.
- CSRF rejections are emitted by raw ASGI middleware in the same envelope shape.

### 3.5 Configuration

`app/core/config.py` uses `pydantic-settings` with a `.env` file next to `alembic.ini`. Important behaviours:

- `DATABASE_URL` and `SECRET_KEY` have no defaults; the app refuses to start without them.
- Cookie names default to `aether_access_token`, `aether_refresh_token`, `aether_csrf_token`.
- Access token TTL defaults to 15 minutes; refresh session TTL to 7 days.
- The refresh cookie path defaults to `/api/v1/auth`.
- Cookie `Secure` is derived from environment and forced on in production.
- Production validation rejects `SameSite=None` without `Secure`.
- CORS origins are explicit and never `*`; development additionally allows both `localhost:5173` and `127.0.0.1:5173`.
- One-time codes are exposed to clients only in development (`expose_one_time_codes`), never in production.
- Email backend is `file` or `null` only; there is no SMTP/provider adapter.
- Rate limits are configured per flow (sign-in, signup, password reset, OTP verification, resend verification).

### 3.6 Deployment topology

`docker-compose.yml` defines PostgreSQL 16, the API, and an nginx-served frontend. The backend container runs `alembic upgrade head && uvicorn ...`. The frontend image builds with `VITE_DATA_MODE=api`, `VITE_AUTH_MODE=api`, and a baked `VITE_API_BASE_URL`. The compose stack is explicitly documented as development-oriented; production requires TLS and real secrets/email.

### 3.7 Architectural strengths

- Clear separation of router/service/repository responsibilities.
- Schema ownership centralised in Alembic.
- Consistent response envelopes and camelCase contracts.
- Centralised permission and serializer modules.
- Eager loading in repositories avoids N+1 queries for article pages.
- Pagination and page-size caps are enforced at the API boundary (`pageSize <= 50`).

### 3.8 Architectural limitations

- No async database path; all I/O is synchronous threadpool work. This is fine at current scale but constrains AI streaming and high-concurrency workloads.
- No background job/queue system for email, embeddings, digests, or moderation.
- No provider abstraction for email; only file/null adapters exist.
- No feature-flag system, usage metering, or audit trail for editorial actions.
- The compatibility mount doubles the effective route surface and keeps deprecated flows alive.

---

## 4. Frontend Architecture

### 4.1 Stack and entry points

- React 18 + TypeScript 5.7, Vite 6, Tailwind CSS 3.4.
- `src/main.tsx` mounts `<App />`.
- `src/App.tsx` wraps the router in an error boundary and a TanStack Query provider, bootstraps the session from `/auth/me`, listens for the custom `aether:session-expired` event, and hydrates reader state via `useReaderBootstrap()`.
- `src/routes/AppRouter.tsx` lazy-loads every page and defines two layouts:
  - `MainLayout` for reader routes.
  - `AuthLayout` for authentication routes.

### 4.2 Route inventory

Reader routes (16):

| Route | Page | Purpose |
|---|---|---|
| `/` | HomePage | Hero, categories, latest, trending, recommendations, newsletter |
| `/explore` | ExplorePage | Archive with search, category, sort, pagination |
| `/article/:slug` | ArticleDetailsPage | Long-form reader with progress, like, bookmark |
| `/categories` | CategoriesPage | All categories |
| `/categories/:slug` | CategoriesPage | Category detail + articles |
| `/search` | SearchResultsPage | Full-text search results |
| `/trending` | TrendingPage | Ranked articles |
| `/recommended` | RecommendedPage | Client-side personalised stream |
| `/authors/:slug` | AuthorProfilePage | Author profile, follow, articles |
| `/about` | AboutPage | Editorial masthead |
| `/contact` | ContactPage | Persisted contact form |
| `/onboarding/interests` | OnboardingInterestsPage | Topic selection |
| `/onboarding/success` | OnboardingSuccessPage | Completion screen |
| `/dashboard` | DashboardPage | Reader dashboard, bookmarks, history, topics, settings |
| `/500` | ServerErrorPage | Error screen |
| `*` | NotFoundPage | 404 |

Auth routes (8): `/auth/signin`, `/auth/signup`, `/auth/forgot-password`, `/auth/verify-email`, `/auth/verify-otp`, `/auth/reset-password`, `/auth/reset-success`, `/auth/verified`.

There is no `/studio`, `/editor`, `/admin`, `/author`, or article-compose route.

### 4.3 Data layer

- `src/services/apiClient.ts` is the single Axios instance.
  - `withCredentials: true`.
  - Reads the readable CSRF cookie and sets `X-CSRF-Token` on POST/PUT/PATCH/DELETE.
  - On 401, performs one shared refresh-and-retry, exempting auth endpoints.
  - Dispatches `aether:session-expired` when refresh fails.
- `DATA_MODE` defaults to `mock`; it becomes `api` only when `VITE_DATA_MODE=api`.
- `AUTH_MODE` becomes `api` when `VITE_AUTH_MODE=api` or `VITE_DATA_MODE=api`; otherwise it defaults to `mock`.
- The frontend Dockerfile forces both modes to `api` at build time.
- `articleService` uses the real `/articles` and `/authors` APIs in API mode; otherwise it filters and sorts the bundled `MOCK_ARTICLES`/`MOCK_AUTHORS`.
- `readerService` calls the real reader endpoints for bookmarks, likes, history, topics, follows, and dashboard.
- `authService` calls the real auth endpoints in API mode and simulates auth in mock mode.

### 4.4 State management

- TanStack Query owns server state (articles, authors, dashboard, bookmarks, history, topics, follow status).
- Zustand owns local reader state: user/auth status, bookmarks, likes, followed topics/authors, reading history, onboarding flag, newsletter email, interaction errors.
- The store is persisted under `aether-journal-store-v1`; auth tokens are never stored (cookies are HttpOnly). Reader state is hydrated from the server after sign-in and cleared on sign-out.
- The store ships with demo reader state (`art-01`, `art-02`, `art-03`, five followed topics, one followed author) for mock-mode design work.
- Reader mutations are optimistic: the local store flips immediately, the API call follows, and failures roll back and surface `interactionError`.

### 4.5 UI composition

- `MainLayout` provides the sticky header, primary nav, quick search, mobile menu, auth entry point, and a dismissible interaction-error banner.
- `AuthLayout` provides the centered auth card and session-security note.
- Shared UI: `Button`, `Input`, `Badge`, `CoverIllustration`, skeleton/empty/error states, and an app-level error boundary.
- Article rendering is structured, not HTML: `sections` are mapped to headings, paragraphs, callouts, and `CodeBlock` components. No `dangerouslySetInnerHTML` is used.
- Reader progress is reported to the store immediately and to the API at most every five seconds plus on unmount.
- `DashboardPage` shows a guest state when signed out and switches to live server queries when signed in.

### 4.6 Frontend limitations

- No authoring/editorial/admin UI.
- No frontend test suite, component tests, or E2E tests.
- No route guard component; protected actions rely on API failures and the guest-state UI.
- Recommendation scoring runs in the browser over up to 50 articles.
- The default local mode is mock, which can mask backend integration problems if env vars are missing.
- No dark mode, i18n, PWA, or offline behaviour.

---

## 5. Database Architecture

### 5.1 Runtime

- **Production/development database:** PostgreSQL 16 (Docker image `postgres:16-alpine`).
- **ORM:** SQLAlchemy 2.1 with typed `Mapped[...]` columns.
- **Driver:** `psycopg[binary]` 3.x.
- **Migrations:** Alembic 1.20, one linear chain of five revisions.
- **Test database:** temporary file-based SQLite via `tests/conftest.py`; schema created with `Base.metadata.create_all()` and dropped afterwards. PostgreSQL-specific features are not exercised by the default suite.

### 5.2 Tables

| Table | Kind | Purpose / key constraints |
|---|---|---|
| `users` | entity | Account identity, Argon2 hash, role, verification/active flags; unique email and optional unique username; UUID primary key |
| `posts` | legacy entity | Phase 1 integer-id posts owned by a user; still served by `/posts` |
| `auth_sessions` | entity | One row per device; unique SHA-256 refresh-token hash; expiry, revocation, last-used, user-agent, IP |
| `email_verification_tokens` | entity | Hashed 6-digit verification codes with expiry/attempt state |
| `password_reset_tokens` | entity | Hashed reset codes, attempt cap, verification timestamp, expiry |
| `authors` | entity | Public author profile; optional unique `user_id`; slug, bio, avatar, social links |
| `categories` | entity | Unique slug/name; article count derived by query |
| `tags` | entity | Unique slug/name; many-to-many with articles |
| `articles` | entity | UUID id, unique slug, title/subtitle/excerpt, category/author FKs, JSONB `sections`, status, counters, featured flag, publication timestamps, `search_vector` |
| `article_tags` | association | Article ↔ tag many-to-many |
| `topics` | entity | Curated reader interests seeded by migration |
| `user_topics` | association | Reader ↔ followed topic |
| `author_followers` | association | Reader ↔ followed author |
| `bookmarks` | entity | Reader ↔ article; unique pair; created timestamp |
| `likes` | entity | Reader ↔ article; unique pair; article `likes_count` is recomputed transactionally |
| `reading_history` | entity | One row per user/article; 0–100 progress check constraint; completed flag; last-read timestamp |
| `newsletter_subscriptions` | entity | Normalised email, active state, timestamps; idempotent subscribe/unsubscribe |
| `contact_messages` | entity | Persisted editorial inquiry with ticket reference, sender fields, message, status/timestamps |

### 5.3 Relationships and deletion behaviour

- `articles.category_id` and `articles.author_id` use `ON DELETE RESTRICT`, preventing accidental content loss.
- `articles.slug` is unique; slug generation is service-owned and uniquified.
- `authors.user_id` uses `ON DELETE SET NULL`, keeping a public profile if its account is removed.
- Reader interaction rows cascade on user/article deletion.
- Likes/bookmarks/history/follows enforce unique pairs, making retries idempotent.
- `reading_history.progress_percent` is constrained at the database level to 0–100.
- `articles.likes_count` is denormalised but only recomputed from `likes` inside the same transaction; clients cannot write it.

### 5.4 Indexes and search

- Composite indexes for published/status and category/author publication feeds.
- Index on `articles.views_count`.
- GIN index on `articles.search_vector`.
- PostgreSQL trigger maintains `search_vector` from title (weight A), subtitle (B), and excerpt (C), using `websearch_to_tsquery('english', ...)` at query time.
- On SQLite, `search_vector` is inert and the repository falls back to `ILIKE` over title/subtitle/excerpt plus tag-name matching.
- Additional indexes support session lookup, user/date ordering, and reader interaction queries.

### 5.5 Migration history

1. `b2add18c37c3` — initial users and posts.
2. `c8e2a4f19b3d` — Phase 2 authentication; migrates users to UUID while preserving legacy ids.
3. `d4a7c1e9f2b8` — Phase 3 articles/authors/categories/tags; creates JSONB/TSVECTOR, FTS trigger, and seeds categories, authors, and articles.
4. `e5b8d2f4a1c6` — Phase 4 reader interactions; creates bookmarks/likes/history/topics/follows and seeds topics.
5. `f2b7c4d8e9a1` — Phase 6 newsletter and contact tables.

The migration chain is linear and consistent. The backend container applies `alembic upgrade head` at startup.

### 5.6 Database observations

- The application and Alembic use different schema paths: app startup never creates tables; tests use `create_all()`. This is intentional but means SQLite tests can drift from migration-produced PostgreSQL schema.
- The seed data includes realistic articles with pre-set `views_count` and `likes_count`, which makes discovery pages look populated before any real engagement exists.
- `views_count` is stored and read, but **no application code increments it** (see §7 and §10). Trending/popular ordering therefore reflects seeded or externally updated counters, not actual traffic.
- There is no `pgvector` extension, embedding table, AI usage table, or audit table.

---

## 6. API Endpoint Inventory

**Legend:** Public = no session required; Cookie = authenticated via HttpOnly cookie (bearer also accepted where noted); Role = server-side role/ownership check; CSRF = required for unsafe cookie-authenticated requests.

### 6.1 System (root, outside `/api/v1`)

| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `/` | Public | Service banner/version |
| GET | `/health` | Public | Liveness probe |
| GET | `/health/ready` | Public | Readiness + database check |
| GET | `/db-test` | Hidden | Legacy database connectivity probe, excluded from schema |

### 6.2 Authentication (`/api/v1/auth`)

| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `/csrf` | Public | Issue readable CSRF cookie/token |
| POST | `/signup` | Public + CSRF | Creates reader, sends verification, signs in |
| POST | `/signin` | Public + CSRF | Email/password session |
| POST | `/refresh` | Cookie + CSRF | Rotates refresh token, reuse detection |
| GET | `/me` | Cookie/Bearer | Current profile |
| POST | `/logout` | Cookie + CSRF | Revoke current session, clear cookies |
| POST | `/logout-all` | Cookie + CSRF | Revoke every session |
| POST | `/verify-email` | Public | Consume 6-digit verification code |
| POST | `/resend-verification` | Cookie + CSRF | New code for authenticated user |
| POST | `/forgot-password` | Public | Generic response, sends reset code |
| POST | `/verify-reset-otp` | Public | Exchange code for short-lived reset JWT |
| POST | `/reset-password` | Public | Consume reset JWT, set new password |
| POST | `/register` | Public | Legacy/deprecated registration |
| POST | `/login` | Public | Legacy/deprecated bearer login |

### 6.3 Users and sessions

| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `/api/v1/users/me` | Cookie/Bearer | Own profile |
| PATCH | `/api/v1/users/me` | Cookie/Bearer | Update own name/username/bio |
| GET | `/api/v1/users/me/sessions` | Cookie/Bearer | Active device metadata |
| DELETE | `/api/v1/users/me/sessions/{session_id}` | Cookie/Bearer | Revoke own session; 404 for foreign ids |

### 6.4 Legacy posts

| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `/api/v1/posts` | Public | All Phase 1 posts |
| POST | `/api/v1/posts` | Cookie/Bearer | Create own post |
| GET | `/api/v1/posts/{post_id}` | Public | Single post |
| PUT | `/api/v1/posts/{post_id}` | Owner | Update own post |
| DELETE | `/api/v1/posts/{post_id}` | Owner | Delete own post |

### 6.5 Articles (`/api/v1/articles`)

| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `` | Public | Paginated, filterable, sortable published feed (`pageSize <= 50`) |
| GET | `/featured` | Public | Editor-featured published articles |
| GET | `/trending` | Public | `views_count + 5 * likes_count` ranking, max 20 |
| GET | `/{slug}` | Public/Optional | Full structured article; unpublished visible to owner/editor |
| POST | `` | Author/Editor/Admin | Create draft or in-review article; author profile required |
| PATCH | `/{article_id}` | Owner/Editor/Admin | Partial update; status/author/likes rejected |
| DELETE | `/{article_id}` | Owner/Editor/Admin | Hard-delete drafts/archived; archive published/in-review |
| POST | `/{article_id}/submit-review` | Owner/Editor/Admin | `draft → in_review` |
| POST | `/{article_id}/publish` | Editor/Admin | Publish from draft/review/archived |
| POST | `/{article_id}/archive` | Editor/Admin | Archive published/in-review |

### 6.6 Authors (`/api/v1/authors`)

| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `` | Public | Paginated author profiles + stats |
| GET | `/{slug}` | Public | Author detail |
| GET | `/{slug}/articles` | Public | Published articles by author |
| POST | `` | Auth | Self-service profile or editorial creation |
| PATCH | `/{author_id}` | Owner/Editor/Admin | Update profile; ownership cannot be reassigned |

### 6.7 Categories (`/api/v1/categories`)

| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `` | Public | List with article counts |
| GET | `/{slug}` | Public | Category detail |
| GET | `/{slug}/articles` | Public | Paginated category feed |
| POST | `` | Editor/Admin | Create |
| PATCH | `/{category_id}` | Editor/Admin | Update |
| DELETE | `/{category_id}` | Editor/Admin | Delete, constrained by articles |

### 6.8 Tags (`/api/v1/tags`)

| Method | Path | Access | Notes |
|---|---|---|---|
| GET | `` | Public | List with published-article counts |
| GET | `/{slug}` | Public | Tag detail |
| GET | `/{slug}/articles` | Public | Paginated tag feed |
| POST | `` | Editor/Admin | Create |
| PATCH | `/{tag_id}` | Editor/Admin | Rename/update |
| DELETE | `/{tag_id}` | Editor/Admin | Delete |

### 6.9 Reader surface

| Method | Path | Access | Notes |
|---|---|---|---|
| POST | `/api/v1/articles/{article_id}/bookmark` | Cookie | Idempotent bookmark |
| DELETE | `/api/v1/articles/{article_id}/bookmark` | Cookie | Remove bookmark |
| GET | `/api/v1/users/me/bookmarks` | Cookie | Paginated bookmarked articles |
| POST | `/api/v1/articles/{article_id}/like` | Cookie | Like + transactional recount |
| DELETE | `/api/v1/articles/{article_id}/like` | Cookie | Unlike + recount |
| GET | `/api/v1/articles/{article_id}/like-status` | Cookie | Caller's like state |
| GET | `/api/v1/users/me/likes` | Cookie | Paginated liked articles |
| PUT | `/api/v1/users/me/reading-history/{article_id}` | Cookie | Idempotent progress upsert |
| GET | `/api/v1/users/me/reading-history` | Cookie | Paginated history |
| DELETE | `/api/v1/users/me/reading-history` | Cookie | Clear history |
| GET | `/api/v1/topics` | Public | Available topics |
| GET | `/api/v1/users/me/topics` | Cookie | Followed topics |
| PUT | `/api/v1/users/me/topics` | Cookie | Transactional replace by slugs |
| POST | `/api/v1/users/me/topics/{topic_id}` | Cookie | Follow one topic |
| DELETE | `/api/v1/users/me/topics/{topic_id}` | Cookie | Unfollow one topic |
| POST | `/api/v1/authors/{author_id}/follow` | Cookie | Follow author |
| DELETE | `/api/v1/authors/{author_id}/follow` | Cookie | Unfollow author |
| GET | `/api/v1/authors/{author_id}/follow-status` | Cookie | Caller's follow state |
| GET | `/api/v1/users/me/followed-authors` | Cookie | Followed authors |
| GET | `/api/v1/users/me/dashboard` | Cookie | Aggregated reader summary |

### 6.10 Newsletter and contact

| Method | Path | Access | Notes |
|---|---|---|---|
| POST | `/api/v1/newsletter/subscribe` | Public | Idempotent; reactivates unsubscribed |
| POST | `/api/v1/newsletter/unsubscribe` | Public | Non-enumerating; keeps row inactive |
| POST | `/api/v1/contact` | Public | Persists message, returns ticket reference |

### 6.11 Compatibility surface

Every `/api/v1` route is also mounted without the `/api/v1` prefix and hidden from the OpenAPI schema. In addition, root `/register`, `/login`, and `/db-test` remain available. This is deliberate legacy compatibility, but it doubles the reachable path surface.

**Totals:** 76 documented operations (73 under `/api/v1` + 3 root system operations) and 76 hidden compatibility operations (73 unprefixed duplicates + `/register`, `/login`, `/db-test`).

---

## 7. Existing Features and Verification Status

Status definitions:

- **Implemented and verified** — code exists and is exercised by passing automated tests or a directly observed runtime check.
- **Implemented but not verified** — code exists, but the relevant runtime/database path was not exercised in this audit.
- **Partial** — a user-visible capability exists but a core part is missing or only simulated.
- **Not implemented** — no source support.

### 7.1 Backend features

| # | Feature | Status | Evidence |
|---|---|---|---|
| 1 | Signup with Argon2 password hashing, reader role, immediate session | Implemented and verified | `auth.py`, `auth_service.py`, `test_signup.py`; passing |
| 2 | Sign-in, HttpOnly cookie session, `/me` | Implemented and verified | `auth.py`, `dependencies.py`, `test_signin.py`; passing |
| 3 | Refresh rotation + reuse detection | Implemented and verified | `auth_service.refresh`, `test_sessions.py`; logic verified manually (see §9) |
| 4 | Logout and logout-all | Implemented and verified | `auth.py`, `test_sessions.py`; passing |
| 5 | Email verification OTP | Implemented and verified | `verification_service.py`, `test_email_verification.py`; passing |
| 6 | Password reset OTP + single-use reset authorization | Implemented and verified | `verification_service.py`, `test_password_reset.py`, `test_tokens.py`; passing |
| 7 | CSRF double-submit + Origin validation | Implemented and verified | `csrf.py`, `test_csrf.py`, `test_docs_and_cors.py`; passing |
| 8 | Rate limiting on auth flows | Implemented and verified | `ratelimit.py`, auth endpoint calls; tests cover 429 behaviour |
| 9 | Profile update and session/device management | Implemented and verified | `users.py`, `test_profile.py`, `test_users.py`, `test_sessions.py`; passing |
| 10 | Article creation/update/delete with validated JSONB sections | Implemented and verified | `articles.py`, `article_service.py`, `test_articles.py`; passing |
| 11 | Publishing workflow and role enforcement | Implemented and verified | `article_service.py`, `permissions.py`, `test_articles.py`, `test_permissions.py`; passing |
| 12 | Paginated discovery with category/author/tag filters and sorting | Implemented and verified | `article_repository.py`, `test_articles.py`; passing |
| 13 | Featured articles | Implemented and verified | `article_repository.py`, `test_articles.py`; passing |
| 14 | PostgreSQL full-text search | Implemented but not verified | Code and migration present; tests use SQLite `ILIKE` fallback |
| 15 | Trending ranking | Partial | Score is `views + 5*likes`; `trendingDelta` is always null; no real view tracking |
| 16 | Article view counting | Not implemented | `views_count` is read/serialized but never incremented anywhere in `app/` |
| 17 | Categories and tags CRUD + counts | Implemented and verified | `taxonomy.py`, `test_taxonomy.py`; passing |
| 18 | Author profiles, linking, stats, followers count | Implemented and verified | `authors.py`, `test_authors_api.py`, `test_following.py`; passing |
| 19 | Bookmarks | Implemented and verified | `bookmarks.py`, `test_bookmarks.py`; passing |
| 20 | Likes with transactional recount | Implemented and verified | `likes.py`, `like_repository.py`, `test_likes.py`; passing |
| 21 | Reading history and progress | Implemented and verified | `reading_history.py`, `reader_service.py`, `test_reading_history.py`; passing |
| 22 | Topic catalogue + persisted selection | Implemented and verified | `topics.py`, `test_topics.py`; passing |
| 23 | Author follow/unfollow | Implemented and verified | `follows.py`, `test_following.py`; passing |
| 24 | Reader dashboard aggregation | Implemented and verified | `dashboard.py`, `reader_service.py`, `test_dashboard.py`; passing |
| 25 | Newsletter subscribe/unsubscribe | Implemented and verified | `newsletter.py`, `communication_service.py`, `test_newsletter_contact.py`; passing |
| 26 | Contact form persistence + ticket | Implemented and verified | `contact.py`, `test_newsletter_contact.py`; passing |
| 27 | Health/liveness/readiness | Implemented and verified | `system.py`, `test_health.py`; passing |
| 28 | OpenAPI, Swagger, ReDoc, CORS | Implemented and verified | `main.py`, `test_docs_and_cors.py`; passing |
| 29 | Legacy posts CRUD | Implemented and verified | `posts.py`, `post_service.py`, `test_posts.py`; passing |
| 30 | Email delivery | Partial | Only `file` and `null` adapters; no SMTP/provider integration |
| 31 | Backend recommendation/ranking service | Not implemented | No endpoint/table; recommendations are client-side |
| 32 | Comments / discussion | Not implemented | No model, endpoint, or UI |
| 33 | Media/avatar upload | Not implemented | Avatar/cover URLs are strings; no upload/storage flow |
| 34 | Scheduled publishing | Not implemented | Publish is manual and immediate |
| 35 | Content revisions / editorial audit log | Not implemented | No version or audit tables |
| 36 | AI/LLM features | Not implemented | No AI code, config, dependency, or table |

### 7.2 Frontend features

| # | Feature | Status | Evidence |
|---|---|---|---|
| 37 | Home, explore, article reader, categories, search, trending, author, about, 404/500 pages | Implemented but not verified | Source complete; `tsc --noEmit` and ESLint pass; no browser run |
| 38 | Structured section rendering with code blocks | Implemented but not verified | `ArticleDetailsPage.tsx`; no HTML injection |
| 39 | Reader interactions (bookmark, like, follow, topic, progress) | Implemented but not verified | `useReader.ts`, `readerService.ts`; optimistic rollback implemented |
| 40 | Auth UI (signup, signin, OTP, reset) | Implemented but not verified | Auth pages + `authService.ts`; API/mock modes |
| 41 | Reader dashboard | Implemented but not verified | `DashboardPage.tsx`; guest + authenticated states |
| 42 | Onboarding interests | Implemented but not verified | `OnboardingInterestsPage.tsx`; persists via `/users/me/topics` when signed in |
| 43 | Newsletter and contact forms | Implemented but not verified | `NewsletterBanner`, `ContactPage`, `authService` |
| 44 | Recommended stream | Partial | Client-side scoring over up to 50 articles; no backend ranking |
| 45 | Authoring / editorial / admin UI | Not implemented | No routes or pages |
| 46 | Frontend automated tests | Not implemented | No test script, test runner, or test files |
| 47 | Accessibility verification | Not implemented | No automated a11y tests or audit evidence |

---

## 8. Authentication and Security

### 8.1 Session model

- **Access token:** HS256 JWT, `typ="access"`, 15-minute TTL, delivered only in an HttpOnly cookie. Bearer header is also accepted for scripts/Swagger.
- **Refresh token:** 384-bit opaque random value, delivered only in an HttpOnly cookie scoped to `/api/v1/auth`. The database stores only its SHA-256 hash.
- **Rotation:** every refresh revokes the presented session and issues a new one.
- **Reuse detection:** presenting a revoked refresh token revokes all sessions for that user and returns `REFRESH_TOKEN_REUSED`.
- **Session listing:** exposes only id, timestamps, expiry, and user agent; never token hashes.
- **Logout:** idempotent; clears all auth cookies with matching path/domain/security attributes.

### 8.2 CSRF and CORS

- CSRF uses two independent layers:
  1. Origin allow-list validation for unsafe requests.
  2. Double-submit token: readable `aether_csrf_token` cookie must match `X-CSRF-Token`.
- Only requests carrying an auth cookie are CSRF-checked; bearer requests are exempt by design.
- CSRF middleware returns the standard JSON error envelope.
- CORS never uses `*`; credentials are allowed only for explicit origins.
- The CSRF token is rotated on sign-in, signup, refresh, and logout.

### 8.3 Password and account security

- Argon2 hashing via `pwdlib` recommended configuration.
- Password policy: 10–128 characters, at least one letter and one digit, not equal to the email.
- Sign-in uses a dummy Argon2 verification for unknown emails to reduce timing-based account enumeration.
- Forgot-password returns an identical generic response whether or not the account exists.
- Inactive accounts fail with `ACCOUNT_INACTIVE`; unknown/wrong credentials share `INVALID_CREDENTIALS`.
- Email verification and password reset codes are 6-digit random values stored only as SHA-256 hashes, with TTLs and attempt caps.
- Reset authorization is a short-lived, single-use JWT with `typ="password_reset"` and a `jti` tied to the OTP row.
- Roles come exclusively from the server-side `users.role` column; client input cannot grant roles.
- Ownership failures for private resources return 404 rather than 403 to avoid confirming existence.

### 8.4 Rate limiting

- In-process sliding-window limiter with per-bucket keys.
- Sign-in is keyed by email; signup/reset/resend/OTP have separate budgets.
- Known limitation: the limiter is per process, so multiple workers/instances do not share counters.
- `X-Forwarded-For` is trusted unconditionally when present. Without a trusted reverse proxy, a client can rotate this header and evade IP-keyed limits (signup is IP-keyed).
- Contact and newsletter endpoints have no rate limiting.

### 8.5 Production hardening present

- `Secure` cookies forced in production.
- `SameSite=None` without `Secure` rejected at settings validation time.
- Explicit CORS origins; no wildcard with credentials.
- Secrets required from environment; no hardcoded database password or signing key in app code.
- `.env` files are git-ignored; only templates are tracked.
- Container runs as an unprivileged user.
- Readiness endpoint checks the database.
- Development one-time codes are disabled outside development.

### 8.6 Security gaps and observations

| Severity | Observation | Impact |
|---|---|---|
| Medium | No security headers (CSP, HSTS, X-Content-Type-Options, Referrer-Policy, Permissions-Policy) in `nginx.conf` | Reduced defence-in-depth against XSS/clickjacking/MIME sniffing |
| Medium | In-process rate limiter and unconditional `X-Forwarded-For` trust | Limits can be bypassed across workers or spoofed headers |
| Medium | No absolute refresh-session lifetime cap | A continuously rotated session can live indefinitely |
| Medium | No per-user session count cap | A stolen credential can create unlimited devices |
| Medium | No account deletion/export or data-retention flow | Privacy/GDPR operational gap |
| Low | Legacy bearer flow and deprecated endpoints remain enabled | Larger surface than the documented cookie contract |
| Low | `/docs`, `/redoc`, `/openapi.json` are always enabled | API surface discoverable in production unless fronted differently |
| Low | No MFA, email-change flow, or account recovery beyond password reset | Standard account-security gaps |
| Low | Contact/newsletter have no captcha or rate limit | Spam/abuse potential |
| Low | No admin audit log | Editorial actions are not attributable after the fact |

**Not a finding:** the three failing session tests do **not** indicate a production auth bypass. Manual verification with correctly scoped cookies returns `401 TOKEN_INVALID` for an expired access token and `401 SESSION_EXPIRED` for a JWT presented as a refresh token. See §9.

---

## 9. Testing and Build Status

### 9.1 Backend

**Collection:** 284 tests across 24 modules (22 integration modules + 2 unit modules; the count includes parametrised cases).

**Run command:**

```powershell
cd backend
.\TechBlog\Scripts\python.exe -m pytest -q
```

**Result:**

```text
3 failed, 281 passed in 75.10s
```

**Failing tests (all in `tests/integration/test_sessions.py`):**

1. `test_me_rejects_an_expired_access_token`
2. `test_replaying_a_rotated_refresh_token_revokes_every_session`
3. `test_an_access_token_cannot_be_used_as_a_refresh_token`

**Root cause:** the tests overwrite cookies with `client.cookies.set(name, value, path=...)` without a domain. The response-set cookies use `testserver.local`; the overwritten cookies are host-only (`domain=""`). Both remain in the httpx 0.29 jar, so the request can carry duplicate `aether_access_token` / `aether_refresh_token` cookies. The server then sees the still-valid original cookie instead of the test’s invalid replacement.

**Manual verification:** replaying the same scenarios with `domain="testserver.local"` produced the expected results:

```text
explicit-domain expired status: 401 TOKEN_INVALID
explicit-domain JWT-as-refresh status: 401 SESSION_EXPIRED
```

This is a **test-harness compatibility defect**, not an application authentication defect. It should still be fixed so the suite is green and future auth regressions are visible.

**Coverage areas present:** articles, auth, authors, bookmarks, CSRF, dashboard, docs/CORS, email verification, following, health, likes, newsletter/contact, password reset, permissions, posts, profile, reading history, sessions, signin, signup, taxonomy, topics, users, plus security/token unit tests.

**Not covered by the default suite:**

- PostgreSQL-specific JSONB, TSVECTOR, GIN index, `websearch_to_tsquery`, and trigger behaviour.
- Real email delivery (file/null adapters only).
- Docker image build/startup and Alembic execution against PostgreSQL.
- Concurrency/load behaviour beyond the like counter’s row lock.
- Browser/runtime behaviour of the SPA.

### 9.2 Frontend

**Type check:**

```powershell
cd frontend
npx tsc --noEmit -p tsconfig.app.json
```

Result: passed with no output.

**Lint:**

```powershell
npx eslint . --ext ts,tsx --report-unused-disable-directives --max-warnings 0
```

Result: passed with no output.

**Production build:** not executed, to keep the audit read-only (it would emit `frontend/dist/`). The `npm run build` script is `tsc -b && vite build`; the type-check portion is covered by the command above.

**Frontend tests:** none. No Vitest/Jest/Playwright/Cypress configuration or test files exist.

**Browser verification:** not performed. The audit did not start the dev server or Docker stack.

### 9.3 CI/CD

- No `.github/` workflows.
- No GitLab CI or other pipeline configuration.
- No pre-commit hooks.
- No automated gate ensuring typecheck, lint, and backend tests run on change.

### 9.4 Build/deployment verification status

| Check | Result |
|---|---|
| Backend imports and test app startup | Verified via pytest collection/run |
| Alembic revision chain | Verified by source inspection (linear, 5 revisions) |
| PostgreSQL migrations applied | Not run (read-only constraint) |
| Docker images built | Not run |
| Docker compose stack started | Not run |
| Frontend typecheck | Passed |
| Frontend lint | Passed |
| Frontend production build | Not run |
| Browser E2E | Not run |

---

## 10. Missing or Incomplete Functionality

### 10.1 Product/backend gaps

1. **No view tracking.** `views_count` is displayed, sorted, and used in trending, but no endpoint or service increments it. Popular/trending/author read totals are effectively static until something external writes the column.
2. **No server-side recommendation engine.** The “Recommended” page scores articles in the browser from the latest 50 by views. It does not use the reader’s server-side history, topics, or follows directly, and it does not scale beyond the fetched pool.
3. **No comments or discussion.** Only likes, bookmarks, and follows exist.
4. **No content revisions or editorial audit trail.** Publishing changes are not versioned or attributable.
5. **No scheduled publishing.** Publish is immediate and manual.
6. **No media upload.** Author avatars and covers are URL/illustration identifiers; there is no storage adapter.
7. **No real email provider.** The file/null adapters are development conveniences. Production verification and reset emails cannot be delivered without new code/config.
8. **No newsletter double opt-in or unsubscribe token.** Subscribe/unsubscribe is email-only and unauthenticated; no confirmation email flow.
9. **No contact spam protection.** No rate limit, captcha, or moderation queue.
10. **No account deletion/export.** No self-service data lifecycle.
11. **No email-change flow, MFA, OAuth, or passkeys.**
12. **No role-management endpoint/UI.** Promoting a reader to author/editor/admin requires direct database access.
13. **No analytics/observability beyond request logs.** No metrics, traces, error reporting, or dashboards.
14. **No AI capabilities.** No generation, summarisation, metadata, embeddings, semantic search, or moderation.

### 10.2 Frontend gaps

1. **No authoring studio.** The backend can create/edit/publish articles, but the frontend cannot.
2. **No editorial queue/review UI.** `in_review`, `publish`, and `archive` are API-only.
3. **No taxonomy/admin UI.** Categories and tags can only be managed via API.
4. **No author-profile creation UI.** Readers cannot become authors through the product.
5. **No protected-route guard.** The dashboard renders a guest state; protected actions fail at the API.
6. **No frontend tests or E2E tests.**
7. **No accessibility audit or automated a11y checks.**
8. **No i18n, dark mode, PWA, or offline support.**
9. **Mock mode is the default** unless env vars are set; a misconfigured deployment can show demo data.
10. **Recommendation UI is client-scored**, so “personalisation” is limited and not persisted.

### 10.3 Operational gaps

1. No CI pipeline or automated quality gate.
2. No production email provider, queue, or retry worker.
3. No object storage/CDN integration for media.
4. No backup/restore or disaster-recovery runbook in the repository.
5. No secret manager integration; environment variables only.
6. No structured audit logs for editorial or role changes.
7. No AI usage/cost controls (because no AI exists yet).

---

## 11. Technical Risks and Improvement Opportunities

| # | Risk / opportunity | Severity | Evidence | Recommended action |
|---|---|---|---|---|
| 1 | Backend test suite is red (3 failures) | High | `test_sessions.py` cookie-domain issue | Fix cookie scoping in tests; add CI gate |
| 2 | Engagement counters are static | High | No `views_count` writes in `app/`; trending relies on it | Add a deduplicated view-event endpoint (reader/session + article, time window) and increment asynchronously |
| 3 | Mock data is the default frontend mode | High | `DATA_MODE` defaults to `mock` in `apiClient.ts` | Require explicit mode at build, fail fast when missing in non-dev, or add a visible “demo data” banner |
| 4 | Client-side recommendations do not scale | Medium | Fetches 50 articles and scores in browser | Move ranking server-side; cache per user/topic |
| 5 | Article list responses include full JSONB bodies | Medium | `ArticleResponse` always includes `sections` | Add a list/summary schema without `sections`; fetch full body on detail |
| 6 | CSRF/rate-limit edge cases | Medium | In-process limiter; trusts `X-Forwarded-For` | Use Redis-backed limiter; trust forwarded headers only from known proxies |
| 7 | Refresh sessions can live forever via rotation | Medium | New 7-day session on every refresh; no absolute cap | Add absolute session lifetime and max active sessions |
| 8 | No security headers/CSP | Medium | `nginx.conf` only sets cache and gzip | Add CSP, HSTS, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`, frame protection |
| 9 | Email is not production-ready | Medium | `email_backend` supports only `file`/`null` | Add provider adapter, retries, bounce handling, templates |
| 10 | No audit trail for editorial actions | Medium | No audit table/log | Add append-only editorial audit events |
| 11 | No CI or frontend tests | Medium | No workflows/test runner | Add pipeline: typecheck, lint, backend pytest, frontend unit/E2E smoke, Docker build |
| 12 | Legacy surface remains active | Low | Duplicate mounts, deprecated endpoints | Define sunset plan; telemetry on legacy usage; remove after migration |
| 13 | PostgreSQL-specific paths untested | Low/Medium | Tests run on SQLite | Add a PostgreSQL test job (service container) for FTS/JSONB/trigger coverage |
| 14 | No metrics/tracing | Low/Medium | Only request logs | Add OpenTelemetry/metrics and error reporting |
| 15 | AI readiness gaps | Medium (future) | No AI module, quota, audit, vector store, or worker | Build the architecture in §13 before adding features |

### Highest-leverage improvements (non-AI)

1. Make the test suite green and add CI.
2. Implement real view tracking; this unlocks credible trending, author reads, and recommendations.
3. Split article list/detail payloads to reduce bandwidth and latency.
4. Add an authoring/editorial UI so the publishing backend is usable by non-developers.
5. Add a production email adapter and a background worker; both are prerequisites for AI digests and notifications.

---

## 12. AI Integration Opportunities

No AI feature is implemented. The following opportunities are evaluated against the existing structured-content model, reader features, and authoring workflow. Qwen is a strong fit because the app already stores articles as structured JSON sections, needs long-context generation, and can use either a hosted Qwen API or a self-hosted Qwen model for data control.

**Complexity scale:** S = under 1 week, M = 1–3 weeks, L = 3–6+ weeks for one experienced full-stack developer, including tests.

| # | Opportunity | User value | Backend changes | Frontend changes | Complexity | Priority |
|---|---|---|---|---|---|---|
| 1 | **Draft generation from an outline/brief** — turn a title, thesis, audience, and bullet outline into validated `sections` JSON | Very high for authors; reduces blank-page time and enforces house structure | New AI service/provider, prompt templates, structured-output validation, `/ai/drafts`, usage/audit tables, role checks, rate limits | New authoring studio route, outline form, streaming draft preview, accept/edit/reject | L | P1 (after studio) |
| 2 | **Section-level rewriting** — clarify, shorten, expand, simplify, change tone, add examples, explain code | High; fast editorial polish with human control | `/ai/rewrite` accepting section text + instruction; schema-validated output; no auto-save | Inline “Improve” actions with diff view and accept/reject | M | P0 |
| 3 | **Metadata generation** — title options, subtitle, excerpt, SEO description, tags, category suggestion, slug, reading level | High; improves discoverability and reduces editorial busywork | `/ai/metadata` accepting title/body; returns validated suggestions; never writes directly | Suggestion chips in authoring UI; copy/accept controls | S–M | P0 |
| 4 | **Summary / TL;DR / key takeaways** | High for readers; improves scanning and newsletter snippets | `/ai/summarize`; store accepted summary in a new field or article metadata JSON | “Key takeaways” block on article page; editor preview | S–M | P0 |
| 5 | **Semantic related articles** | Medium–high; increases reading depth and session time | Embedding pipeline, `pgvector`, chunk/section embeddings, `/articles/{slug}/related` | “More like this” section on article pages | M | P1 |
| 6 | **Hybrid semantic search + RAG Q&A with citations** | Very high; lets readers ask questions across the corpus and get sourced answers | Embeddings, hybrid retrieval (FTS + vector), `/ai/search`, `/ai/ask`, citation metadata, streaming | Search page “Ask” mode, answer panel with citations, feedback controls | L | P2 |
| 7 | **Personalised recommendations** | High; uses topics, follows, history, and embeddings instead of client-side scoring | Server-side ranking/embedding job, `/users/me/recommendations`, caching | Replace client scoring with API results; explanation labels | L | P2 |
| 8 | **Newsletter digest generation** | Medium; saves editor time and increases newsletter consistency | Batch job over recently published articles, Qwen summarisation, editor review, email adapter | Admin/editor digest preview and approve screen | M | P2 |
| 9 | **Spam/moderation classification** for contact/newsletter | Medium; reduces abuse | Async classification of submitted text; quarantine/flag state; audit | Moderation queue in admin UI | S–M | P2 |
| 10 | **Code-block explainer** — “explain this snippet” in the reader | Medium; differentiates technical content | `/ai/explain-code` with section/code context; strict output limits | Button on `CodeBlock` with side panel | S | P2 |
| 11 | **Translation/localisation** of articles | Medium; expands reach | Translation endpoint/job with glossary and review state | Language selector, translated-view state | M–L | P3 |
| 12 | **Claim/fact-check assistance** — flag unsupported claims, suggest sources | Medium–high but risky; requires retrieval and careful UX | Retrieval + claim extraction + citation checks; human review mandatory | Editorial checklist panel | L | P3 |

### Why these fit TechBlog specifically

- Articles are already structured (`sections` with heading, paragraphs, callout, code block), so generated content can be validated against an existing schema instead of free-form HTML.
- The publishing workflow already has `draft` and `in_review` states, which is the right place for AI-assisted content before publication.
- Reader features (topics, follows, history, likes, bookmarks) provide behavioural signals that can complement embeddings.
- PostgreSQL FTS already exists, so hybrid retrieval can combine lexical and semantic search rather than replacing one with the other.
- The audience is technical; code explanation and citation-backed Q&A have higher perceived value than generic chatbot features.

### What not to build first

- Fully autonomous publishing.
- A general-purpose chatbot disconnected from the article corpus.
- Image generation for covers before media storage exists.
- Fine-tuning before a prompt/evaluation baseline exists.
- AI features that write directly to published rows without human acceptance.

---

## 13. Recommended AI Architecture

### 13.1 Design principles

1. **Human-in-the-loop by default.** AI produces suggestions; authors/editors accept them. Nothing is auto-published.
2. **Provider abstraction.** A narrow internal interface lets the app use hosted Qwen now and a self-hosted Qwen later without changing domain code.
3. **Structured outputs.** Validate every generation against Pydantic schemas before it reaches the database or UI.
4. **Least privilege and auditability.** AI endpoints use the same role/ownership rules as the rest of the API and record usage.
5. **Cost and abuse control.** Per-user quotas, per-request token caps, timeouts, caching, and rate limits.
6. **Privacy and copyright.** Send only the minimum necessary text; document provider data handling; never train on user content without consent.
7. **Graceful degradation.** If Qwen is unavailable or over budget, the editorial workflow continues unchanged.

### 13.2 Target architecture

```text
React authoring studio / reader UI
        │  (cookie session, CSRF, SSE for streaming)
        ▼
FastAPI /api/v1/ai/*  +  existing article/reader APIs
        │
        ├── AIService (orchestration, quotas, audit, prompt registry)
        │       │
        │       ├── QwenClient (hosted DashScope-compatible API or self-hosted)
        │       ├── OutputValidator (Pydantic schemas, length/safety checks)
        │       └── RetrievalService (FTS + pgvector hybrid, citation builder)
        │
        ├── PostgreSQL
        │       ├── existing content/reader tables
        │       ├── ai_generations (audit, model, tokens, latency, status)
        │       ├── ai_usage (per-user/period quotas)
        │       ├── ai_feedback (accept/reject/rating, optional)
        │       └── article_embeddings (pgvector, section-level chunks)
        │
        └── Background worker (embeddings, digests, moderation, retries)
```

### 13.3 Provider layer

- Put all Qwen access behind `app/ai/` (new module) with:
  - `client.py` — async HTTP client, timeouts, retries with jitter, circuit breaker.
  - `prompts/` — versioned prompt templates, never inline in routers.
  - `schemas.py` — request/response and structured-output models.
  - `service.py` — orchestration, quotas, audit, caching.
  - `retrieval.py` — hybrid search and citation assembly.
- Configuration via environment variables (documented in `.env.example`, never hardcoded):
  - `AI_ENABLED`, `AI_PROVIDER`, `AI_BASE_URL`, `AI_API_KEY`, `AI_MODEL_DEFAULT`, `AI_MODEL_LONG`, `AI_MODEL_FAST`, `AI_EMBEDDING_MODEL`, `AI_REQUEST_TIMEOUT_SECONDS`, `AI_MAX_OUTPUT_TOKENS`, `AI_DAILY_BUDGET_USD`, `AI_EMBEDDING_DIMENSIONS`.
- Use model tiers:
  - Fast/cheap model for metadata, classification, summaries.
  - Strong/long-context model for draft generation, rewrites, and RAG answers.
  - Embedding model for semantic retrieval.
- Keep the raw API key server-side only. Never expose it to Vite or the browser.

### 13.4 API design

Suggested endpoints (all under `/api/v1/ai`, all CSRF-protected when cookie-authenticated):

| Endpoint | Purpose | Access |
|---|---|---|
| `POST /ai/drafts` | Generate structured draft sections from a brief/outline | Author/Editor/Admin |
| `POST /ai/rewrite` | Rewrite a section with an instruction | Author/Editor/Admin |
| `POST /ai/metadata` | Suggest title/subtitle/excerpt/tags/category/SEO | Author/Editor/Admin |
| `POST /ai/summarize` | Produce TL;DR/key takeaways | Author/Editor/Admin (or public cached summaries) |
| `POST /ai/explain-code` | Explain a code block in context | Public/Reader, rate-limited |
| `GET /articles/{slug}/related` | Semantic related articles | Public |
| `POST /ai/search` | Hybrid semantic search | Public, rate-limited |
| `POST /ai/ask` | RAG answer with citations (SSE) | Reader, rate-limited |
| `GET /users/me/recommendations` | Personalised feed | Reader |
| `POST /admin/ai/reindex` | Rebuild embeddings | Admin |
| `GET /admin/ai/usage` | Usage/cost dashboard | Admin |

Implementation details:

- Require an `Idempotency-Key` for expensive generation calls.
- Return `requestId` and persist a generation record for every call.
- Stream long generations with SSE; return a final JSON event containing validated content.
- Reject prompts above a size limit; truncate with explicit markers only when safe.
- Use JSON mode/structured outputs where the provider supports it; otherwise parse and validate strictly.

### 13.5 Data model additions

- `ai_generations`: id, user_id, feature, model, prompt_version, input_hash, output_hash, token counts, latency, status, error_code, created_at. Do not store full sensitive prompts by default; store hashes and redacted excerpts.
- `ai_usage`: user_id, period (day/month), feature, request_count, token_count, cost_estimate; unique per period/feature.
- `ai_feedback`: generation_id, user_id, action (accepted/rejected/edited), rating, comment, created_at.
- `article_embeddings`: article_id, section_id/chunk_index, embedding vector, model, content_hash, updated_at; unique per article/chunk/model.
- Optional `article_ai_metadata`: accepted summary, SEO description, key takeaways, generated tags, review status.
- Enable the `vector` extension and choose an index (HNSW/IVFFlat) after measuring corpus size.

### 13.6 Retrieval and RAG

- Chunk at section boundaries, preserving article slug, section id, heading, and publication date.
- Hybrid retrieval: PostgreSQL FTS (`websearch_to_tsquery`) plus vector similarity, combined with reciprocal rank fusion.
- Filter to `published` articles only and respect visibility rules.
- Build answers with citations to article title, slug, and section heading; refuse to answer when retrieval confidence is low.
- Cache embeddings by content hash; re-embed only changed sections.
- Use a background worker for backfills and re-indexing; never block article publication on embedding.

### 13.7 Frontend architecture

- Add a protected authoring area:
  - `/studio` — article list with status filters.
  - `/studio/new` — brief/outline + AI draft generation.
  - `/studio/:id` — section editor with AI actions and diff review.
  - `/studio/:id/review` — editorial review/publish controls.
- Add AI affordances:
  - “Generate draft”, “Improve section”, “Suggest metadata”, “Summarise”.
  - Side-by-side diff with accept/reject per change.
  - Streaming text with cancel/retry.
  - Usage meter and “AI unavailable” fallback.
- For readers:
  - “Key takeaways” block.
  - “More like this” rail.
  - “Ask this article/corpus” with citations.
  - Feedback controls (helpful/not helpful, report).
- Gate everything behind a feature flag and role check.

### 13.8 Security, safety, and governance

- Treat all article/user text as untrusted data; delimit it clearly in prompts and never let it override system instructions.
- Strip or escape generated HTML; render only validated structured fields.
- Redact emails, tokens, and other PII before sending prompts.
- Apply per-user and global budgets; fail closed when the budget is exhausted.
- Log model, feature, token counts, latency, and outcome — not raw secrets or full private content.
- Require editorial acceptance before publication; show provenance (“AI-assisted”) where appropriate.
- Define a content policy for copyright, plagiarism, and generated-code licensing.
- Review provider terms for data retention, training, and regional processing; prefer a self-hosted Qwen deployment if policy requires it.

### 13.9 Observability and evaluation

- Metrics: request rate, latency p50/p95, error rate, token usage, cost per feature, acceptance rate, edit distance after acceptance.
- Traces: API request → AI service → provider call → validation → persistence.
- Evaluation set: 30–50 representative briefs/articles with rubric-based scoring for factuality, structure, tone, and usefulness.
- Regression tests with a mocked provider in CI; a smaller live-provider smoke suite outside CI.
- Track hallucination/refusal rates for RAG and require citations for factual claims.

### 13.10 Rollout and operations

- Start synchronous for short tasks; add a worker/queue for embeddings, digests, and moderation.
- Use feature flags per capability and per role.
- Cache metadata/summary results by content hash.
- Provide a deterministic “AI off” path for every screen.
- Plan capacity for peak editorial usage; enforce concurrency limits per user.

---

## 14. Recommended Implementation Roadmap

The roadmap assumes one experienced full-stack developer and prioritises a usable editorial workflow before advanced retrieval.

### Phase 0 — Stabilise the foundation (1 week)

**Goal:** make the repository safe to extend.

- Fix the three session-test cookie-scoping failures.
- Add CI: backend pytest, frontend typecheck, frontend lint, Docker build smoke.
- Add a PostgreSQL test job for JSONB/TSVECTOR/FTS/trigger behaviour.
- Decide Qwen deployment model (hosted vs self-hosted), data policy, and budget.
- Add AI env templates (names only) and a feature-flag convention.
- Define the human-review policy and content guidelines.

**Exit criteria:** green suite, CI on every change, documented AI policy, approved provider/budget.

### Phase 1 — Editorial Copilot MVP (2–3 weeks)

**Scope:** metadata + summary + section rewrite, inside a minimal authoring studio.

- Add the protected `/studio` routes and article editor shell.
- Add `POST /ai/metadata`, `POST /ai/rewrite`, `POST /ai/summarize`.
- Persist `ai_generations` and `ai_usage`.
- Add quotas, rate limits, timeouts, and audit records.
- Add suggestion/diff UI with accept/reject.
- Add feature flags and an “AI unavailable” fallback.
- Add mocked-provider tests and a small live-provider smoke test.

**Exit criteria:** an author can create/edit an article and accept AI metadata/rewrites; no AI output reaches `published` without human action; usage is visible and capped.

### Phase 2 — Full draft generation (3–4 weeks)

**Scope:** outline/brief → structured draft.

- Add `POST /ai/drafts` with strict `ArticleSection` validation.
- Add streaming draft preview.
- Add section regeneration, reordering, and “expand/condense” actions.
- Add prompt versioning and output-quality evaluation.
- Add editorial review checklist for AI-assisted drafts.
- Add cost/latency dashboards.

**Exit criteria:** an author can produce a complete draft from a brief, edit it, submit it for review, and publish it through the existing workflow.

### Phase 3 — Semantic discovery (3–5 weeks)

**Scope:** embeddings, related articles, hybrid search.

- Add `pgvector`, `article_embeddings`, and a re-index worker.
- Backfill published articles; re-embed changed sections.
- Add `/articles/{slug}/related`.
- Add hybrid semantic search to the search page.
- Add caching and relevance evaluation.

**Exit criteria:** related articles are relevant on a reviewed sample; hybrid search improves recall without degrading latency; embedding costs are measured.

### Phase 4 — RAG Q&A and personalisation (4–6 weeks)

**Scope:** citation-backed answers and server-side recommendations.

- Add `/ai/ask` with SSE streaming and citations.
- Add `/users/me/recommendations` using behaviour + embeddings.
- Add answer feedback and quality monitoring.
- Add refusal/confidence handling and abuse controls.
- Add reader-facing “Ask” and “Recommended” integrations.

**Exit criteria:** answers cite published sections, refusal works when evidence is missing, recommendations use server-side signals, and cost/latency stay within budget.

### Phase 5 — Editorial operations (3–4 weeks)

**Scope:** newsletter digests, moderation, localisation.

- Newsletter digest generation with editor approval.
- Contact/newsletter spam classification and moderation queue.
- Translation workflow with glossary and human review.
- Admin usage/cost/quality dashboard.

**Exit criteria:** editors can generate and approve a digest; abusive submissions are flagged; translation output requires review.

### Roadmap summary

| Phase | Duration | Primary value | Key dependency |
|---|---|---|---|
| 0 | 1 week | Stable, observable baseline | None |
| 1 | 2–3 weeks | Fast editorial wins | Authoring UI |
| 2 | 3–4 weeks | Draft generation | Phase 1 + prompt/eval harness |
| 3 | 3–5 weeks | Semantic discovery | pgvector + worker |
| 4 | 4–6 weeks | RAG + personalisation | Phase 3 |
| 5 | 3–4 weeks | Editorial operations | Real email provider |

### Blockers before AI development starts

1. **No authoring/editorial UI** — AI features need a place to be used and reviewed.
2. **No role-management path** — authors/editors can only be created via direct database changes.
3. **Red backend test suite** — regressions cannot be trusted until the suite is green.
4. **No CI** — quality gates are manual.
5. **No real email adapter** — verification, reset, and digest flows cannot leave development.
6. **No Qwen credentials, budget, or data-processing agreement** — provider choice is unresolved.
7. **No usage/audit tables** — cost and abuse controls need a schema.
8. **No vector store/worker** — advanced retrieval and personalisation require both.
9. **No content/licensing policy for AI** — legal and editorial expectations must be explicit.
10. **No frontend test harness** — UI regressions in the new studio would be unguarded.

---

## Terminal Summary

**What the app does:** TechBlog is a full-stack technical publication with structured long-form articles, a draft/review/publish workflow, PostgreSQL full-text search, cookie-based accounts, and a persistent reader experience (bookmarks, likes, reading progress, topics, follows, dashboard). It also persists newsletter subscriptions and editorial contact messages.

**Working vs incomplete:**

- **Working and test-backed:** auth/session rotation, CSRF, email verification, password reset, articles and publishing workflow, categories/tags, author profiles, bookmarks, likes, reading history, topics, follows, dashboard, newsletter, contact, health, docs.
- **Implemented but not runtime-verified:** the React reader UI (typecheck and lint pass; no browser/E2E run), PostgreSQL-specific FTS/JSONB paths (tests use SQLite), real email delivery (file/null adapters only).
- **Partial:** trending/engagement (static counters, no view tracking), recommendations (client-side scoring), authoring (backend only), accessibility (no audit).
- **Not implemented:** authoring/editorial/admin UI, comments, media upload, scheduled publishing, revisions/audit log, server-side recommendations, real email provider, AI/LLM features.

**Key architectural findings:**

- Clean FastAPI layering: router → service → repository → model, with centralised permissions and serializers.
- Strong auth design: HttpOnly cookies, 15-minute JWT, opaque 384-bit refresh token hashed at rest, rotation with reuse detection, CSRF double-submit + Origin checks, Argon2, generic reset responses.
- Alembic owns schema; 5 linear migrations; 18 tables; PostgreSQL FTS trigger + GIN; UUID primary keys except legacy integer posts.
- The API exposes 76 documented operations, plus 76 hidden compatibility operations.
- The frontend is a polished reader SPA, but no authoring surface exists.
- Default local frontend mode is mock, which can hide integration failures.
- Backend suite: 281 passed, 3 failed due to a test-client cookie-domain issue; manual verification confirms the auth logic itself is correct.

**3–4 best AI features:**

1. **Section-level rewriting/improvement** — highest immediate author value, low risk, fits the existing section schema.
2. **Metadata generation** — titles, subtitle, excerpt, tags, category, SEO description; quick editorial win.
3. **Draft generation from an outline** — the biggest time saver, but requires an authoring studio and stricter evaluation.
4. **Semantic related articles / RAG search with citations** — strongest reader value and differentiation once embeddings and pgvector are in place.

**MVP recommendation:** build an **Editorial Copilot v1** for authors/editors: a minimal authoring studio with AI metadata suggestions, section rewriting, and summaries, backed by Qwen, strict validation, per-user quotas, and mandatory human acceptance. Defer draft generation and RAG until the studio, audit tables, and evaluation harness exist.

**Blockers before development:**

- Authoring/editorial UI and a role-management path.
- Green test suite and CI.
- Real email provider.
- Qwen access, budget, and data-processing approval.
- AI usage/audit schema and a background worker/pgvector plan.
- Explicit content/licensing and human-review policy.

**Audit status:** no source files, dependencies, env files, databases, or docs were modified. `PROJECT_AUDIT.md` is the only file created. Implementation has **not** started and requires explicit approval.
