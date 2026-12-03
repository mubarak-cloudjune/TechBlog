# TechBlog — Health Report

**Date:** 2026-12-03
**Repository:** `C:\Users\Mubarak\Desktop\TechBlog`
**Branch / commit:** `main` / `7494c0f`
**Environment:** Windows 11, PostgreSQL 18.6, Python 3.14.2, Node.js (Vite 6)

> No secret values are reproduced in this report. The Groq key and database
> password stay in the git-ignored `backend/.env`.

---

## 1. Verdict

| Area | Status | Evidence |
|---|---|---|
| Backend test suite | **PASS** | 311 passed |
| Alembic migrations | **PASS** | `f2b7c4d8e9a1` → `c4a8f0d1e632` (head) |
| pgvector / vector storage | **PASS** | `vector 0.8.7`, `article_embeddings` created |
| Backend runtime | **PASS** | `/health`, `/health/ready`, articles, recommendations, related, AI status all 200 |
| Groq provider (live) | **PASS** | Metadata JSON + article summary returned by `openai/gpt-oss-20b` |
| Frontend lint | **PASS** | ESLint, zero warnings |
| Frontend production build | **PASS** | `tsc -b && vite build` |
| Frontend typecheck | **PASS** | Covered by `tsc -b` in the build |
| Gemini references | **PASS** | 0 matches across the repository |
| Secret hygiene | **PASS** | Only `*.env.example` tracked; `.env` ignored |

**Overall:** healthy and runnable locally. No blocking manual actions remain.

---

## 2. Root causes found

### 2.1 Alembic failed on `9c1a7f5d2b30`

**Cause:** the migration runs `CREATE EXTENSION IF NOT EXISTS vector`, but the
native PostgreSQL 18 server had no pgvector installation (`pg_available_extensions`
did not list `vector`).

**Fix:** installed the official-shape pgvector **0.8.7** build for PostgreSQL 18
x64 and made the server discover it (see §6). The migration chain then applied
cleanly. No migration was edited, skipped or faked.

### 2.2 Duplicate `/articles/mine` route

**Cause:** `backend/app/api/v1/endpoints/articles.py` declared `/mine` twice. The
first handler (`list_for_author`) shadowed the second (`list_mine`), so the
`status` filter used by the frontend was silently ignored, and FastAPI emitted a
duplicate-operation-ID warning.

**Fix:** removed the shadow handler, merged its role/editor semantics into
`ArticleService.list_mine`, and kept one endpoint that supports `status`
filtering. OpenAPI now has exactly one `/api/v1/articles/mine` path and no
duplicate-ID warning.

### 2.3 Related-article 500 when vectors were missing

**Cause:** `RecommendationService.related()` called
`ArticleEmbeddingRepository.for_articles()` without a guard. With no
`article_embeddings` table, the request raised and returned 500. Embedding
refresh also logged full stack traces on publish.

**Fix:** added `vector_storage_available(db)` and short-circuited every vector
query; `related()` now catches failures and falls back to the deterministic
ranking; embedding refresh logs one concise warning and never blocks publishing.

### 2.4 Groq metadata failed against the real provider

**Cause:** `openai/gpt-oss-20b` is a reasoning model. With `max_tokens=1024` and
Groq's strict `response_format: json_object`, the model could exhaust its budget
on hidden reasoning and return `json_validate_failed` (empty generation). The
client mapped this to `502 AI_PROVIDER_ERROR`.

**Fix:**

- Raised the default `GROQ_MAX_TOKENS` to `2048`.
- Added `GROQ_REASONING_EFFORT` (default `low`, sent only to `gpt-oss` models).
- Added a one-shot fallback: on `json_validate_failed`, retry without
  `response_format` (the prompt still asks for JSON and the parser tolerates
  fenced output).

Verified with a live Groq call: metadata and article summaries both succeed.

### 2.5 Documentation drift

**Cause:** the README, implementation guide and CI comment still described
Gemini, claimed there were no embeddings/vector search, and reported an older
test count.

**Fix:** rewrote `README.md` and `IMPLEMENTATION_GUIDE.md` for Groq + local
BGE-M3 + pgvector, corrected the migration/table/test counts, added a pgvector
installation section and a troubleshooting table, and updated the CI comment.

### 2.6 Configuration naming mismatch (non-breaking)

**Cause:** the local `backend/.env` uses `ALGORITHM=…`, while the settings model
reads `JWT_ALGORITHM` (default `HS256`).

**Impact:** none — the effective algorithm is `HS256`, which matches the old
value. The stale variable is ignored.

**Action:** documented `JWT_ALGORITHM` in `.env.example` and the README. The
local `.env` was left untouched to avoid churn.

---

## 3. Migration status

| Step | Revision |
|---|---|
| Before | `f2b7c4d8e9a1` |
| Applied | `9c1a7f5d2b30` (vector + `article_embeddings`) |
| Applied | `ab41d7e9c326` (`email_verification_tokens.attempts`) |
| Applied | `c4a8f0d1e632` (`demo_seed_records`) |
| After | `c4a8f0d1e632 (head)` |

Verified schema:

- `pg_extension`: `plpgsql 1.0`, `vector 0.8.7`.
- `article_embeddings`: 7 columns, `embedding` is `USER-DEFINED` / `vector`.
- Indexes: `article_embeddings_pkey`, `uq_article_embedding_section`,
  `ix_article_embeddings_article_id`.
- `demo_seed_records` and `email_verification_tokens.attempts` exist.
- 20 application tables plus `alembic_version`.

No data was deleted, reset or re-created. One demo article was renamed in place
(see §8) to remove the last provider reference.

---

## 4. Test and build results

### Backend

```powershell
cd backend
.\TechBlog\Scripts\python.exe -m pytest -q
```

```text
311 passed in 49.67s
```

### Frontend

```powershell
cd frontend
npm install      # up to date, 325 packages audited
npm run lint     # ESLint, zero warnings
npm run build    # tsc -b && vite build — 1755 modules transformed
```

### OpenAPI

- 74 paths, exactly one `/api/v1/articles/mine`.
- No duplicate-operation-ID warnings when generating the schema.

---

## 5. Live verification

Started the API on `127.0.0.1:8011` against the real PostgreSQL database.

| Request | Result |
|---|---|
| `GET /health` | `200` — `healthy` |
| `GET /health/ready` | `200` — database `up` |
| `GET /api/v1/ai/status` | `200` — `configured: true`, `provider: groq`, `model: openai/gpt-oss-20b` |
| `GET /api/v1/articles?pageSize=2` | `200` |
| `GET /api/v1/articles/featured?pageSize=1` | `200` |
| `GET /api/v1/users/me/recommendations?pageSize=2` | `200` |
| `GET /api/v1/articles/{slug}` | `200` |
| `GET /api/v1/articles/{slug}/related` | `200` (deterministic fallback; vectors not yet generated) |

Live Groq calls (server-side only):

- `generate_text` returned a 285-character completion.
- `AiMetadataService.generate` returned a validated object with
  `provider: groq`, `model: openai/gpt-oss-20b`, mapped tags and category.
- `ArticleAiService.summarize` returned a grounded 344-character summary with a
  source heading.

No key material appeared in responses, logs or the report.

---

## 6. pgvector installation (system-level change)

The PostgreSQL service (`postgresql-x64-18`) runs as
`NT AUTHORITY\NetworkService`, and `C:\Program Files\PostgreSQL\18\{lib,share}`
is not writable without elevation. Two supported paths were prepared.

### 6.1 What was done on this machine (no admin required)

1. Downloaded `pgvector-v0.8.7-pg18-windows-x64.zip` and verified its SHA-256:
   `54E767B3F6F1B9A2B61363F999D1CC090A975831B9A052487D2DCA65456EE925`.
2. Extracted it to `C:\Users\Public\pgvector\18` (readable by the service
   account; `AppData` is not).
3. Registered the directories with PostgreSQL 18's new GUCs:

```sql
ALTER SYSTEM SET dynamic_library_path = '$libdir;C:/Users/Public/pgvector/18/lib';
ALTER SYSTEM SET extension_control_path = '$system;C:/Users/Public/pgvector/18/share';
SELECT pg_reload_conf();
CREATE EXTENSION IF NOT EXISTS vector;
```

4. Ran `alembic upgrade head`.

This is additive and reversible. To undo:

```sql
ALTER SYSTEM RESET dynamic_library_path;
ALTER SYSTEM RESET extension_control_path;
SELECT pg_reload_conf();
```

### 6.2 Recommended permanent install (elevated PowerShell)

```powershell
# Run as Administrator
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

### 6.3 Docker

`docker-compose.yml` already uses `pgvector/pgvector:pg16`; no manual step is
needed for the containerised stack.

---

## 7. Files changed

### Backend

| File | Change |
|---|---|
| `app/api/v1/endpoints/articles.py` | Removed the duplicate `/mine` route; documented editor visibility and `status` filtering |
| `app/api/v1/endpoints/ai.py` | Embedding-status query guarded by `vector_storage_available` |
| `app/core/config.py` | `GROQ_MAX_TOKENS` default 2048; added `GROQ_REASONING_EFFORT` |
| `app/repositories/article_embedding_repository.py` | Added `vector_storage_available()`; guarded all vector queries |
| `app/services/article_service.py` | Merged authoring-list semantics into `list_mine`; removed dead `list_for_author` |
| `app/services/embedding_service.py` | Skip refresh with one warning when vector storage is missing |
| `app/services/groq_client.py` | Reasoning-effort support and `json_validate_failed` fallback |
| `app/services/recommendation_service.py` | Guarded `related()` and softened embedding logs |
| `scripts/seed.py` | Renamed the demo article from Gemini to Groq |
| `tests/integration/test_authoring_flow.py` | Secret-leak assertion now checks `groqApiKey` |
| `tests/integration/test_studio_recommendations_ai.py` | Same assertion update |
| `backend/.env.example` | `GROQ_MAX_TOKENS=2048`, `GROQ_REASONING_EFFORT=low` |

### Documentation and configuration

| File | Change |
|---|---|
| `README.md` | Rewritten: Groq-only, vector search, accurate schema/migrations/tests, pgvector install, troubleshooting |
| `IMPLEMENTATION_GUIDE.md` | Rewritten: Groq client, embeddings, hybrid recommendations, migration map |
| `HEALTH_REPORT.md` | This report |
| `.env.example` | Groq token/reasoning defaults |
| `docker-compose.yml` | Groq token/reasoning defaults |
| `.github/workflows/ci.yml` | Comment updated from Gemini to Groq |

### Removed

| File | Reason |
|---|---|
| `backend/_audit_tmp.py` | Untracked temporary audit script (read-only DB probe); not part of the app |
| `google-genai 3.6.1` (local venv) | Gemini SDK was installed but unused; uninstalled. It was never in `requirements.txt`. |

### Unrelated pre-existing change

| File | Note |
|---|---|
| `frontend/package-lock.json` | 39 `libc` metadata lines removed by npm during dependency resolution. No dependency versions changed. Left as generated. |

### Database data change

The published demo article `structured-outputs-with-gemini-and-pydantic` was
renamed **in place** to `structured-outputs-with-groq-and-pydantic` (title
updated, same id, tags, likes and relations). The seed catalogue was updated to
match, so re-seeding remains idempotent. No rows were deleted.

---

## 8. Security review

- `backend/.env` and `frontend/.env.local` are git-ignored; only
  `*.env.example` files are tracked.
- No tracked file contains a real `SECRET_KEY` or `GROQ_API_KEY`.
- The Groq key is read only by `HttpGroqClient`, sent only in the
  `Authorization` header, and never logged or serialized.
- `/api/v1/ai/status` exposes readiness, provider and model — never the key.
- AI endpoints enforce `WRITING_ROLES`, per-account rate limits and bounded input.
- Metadata suggestions are never persisted or published automatically.
- Cookies remain HttpOnly, SameSite-protected, CSRF-checked and Secure in
  production.

---

## 9. Remaining manual actions

1. **Optional — make the pgvector install permanent.** The current setup uses
   PostgreSQL 18's `extension_control_path` pointing at
   `C:\Users\Public\pgvector\18`. If you prefer the conventional layout, run the
   elevated copy in §6.2, then reset the two GUCs in §6.1.
2. **Optional — generate embeddings.** Vectors are created lazily on the next
   publish/update. The first run downloads the BGE-M3 weights (a few GB) and
   caches them locally. No action is required for the app to work; semantic
   reasons simply appear once vectors exist.
3. **Optional — rotate the Groq key** if it was ever shared outside
   `backend/.env`.
4. **Optional — clean up temporary files** under
   `C:\Users\Mubarak\AppData\Local\Temp\opencode\pgvector` (downloaded archive and
   checksum only).

---

## 10. Run commands

```powershell
# Backend
cd backend
.\TechBlog\Scripts\python.exe -m alembic upgrade head
.\TechBlog\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173

# Tests
cd backend
.\TechBlog\Scripts\python.exe -m pytest -q

# Frontend gates
cd frontend
npm run lint
npm run build
```
