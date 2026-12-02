"""Aether Journal API application entry point.

Run from the `backend/` directory:

    uvicorn app.main:app --reload

Schema creation is owned by Alembic (`alembic upgrade head`); the application
never calls `create_all()` so migrations stay the single source of truth.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.api.v1.endpoints.system import router as system_router
from app.core.config import get_settings
from app.core.csrf import CsrfProtectionMiddleware
from app.core.exceptions import register_exception_handlers
from app.core.logging import REQUEST_ID_HEADER, RequestLoggingMiddleware, configure_logging
from app.database.connection import engine

logger = logging.getLogger("aether.app")

OPENAPI_TAGS: list[dict[str, object]] = [
    {
        "name": "System",
        "description": "Service banner, liveness and readiness probes.",
    },
    {
        "name": "Authentication",
        "description": (
            "Cookie-based sessions: signup, sign-in, refresh, logout, CSRF token "
            "bootstrap, email verification and password reset."
        ),
    },
    {
        "name": "Users",
        "description": "The authenticated reader's own profile.",
    },
    {
        "name": "Sessions",
        "description": "Active devices for the signed-in reader, and revocation.",
    },
    {
        "name": "Articles",
        "description": (
            "JSONB-structured articles: paginated discovery with category, author, "
            "tag and full-text filters, single-article reads, drafting and editing. "
            "Only `published` articles are public."
        ),
    },
    {
        "name": "Publishing",
        "description": (
            "The editorial workflow — `draft -> in_review -> published -> archived`. "
            "Status changes are not accepted from generic PATCH payloads; each "
            "transition has its own permission-checked endpoint (editors/admins "
            "publish and archive)."
        ),
    },
    {
        "name": "Authors",
        "description": (
            "Author profiles, a separate entity from login accounts. A profile may "
            "exist without a user and at most one profile may be linked to an account."
        ),
    },
    {
        "name": "Categories",
        "description": "Public categories; creation and edits require editor/admin.",
    },
    {
        "name": "Tags",
        "description": "Public tags and article-tag links; management requires editor/admin.",
    },
]

API_DESCRIPTION = """
Backend API for the Aether Journal digital reading platform.

**Phase 3 scope** — the publishing system on top of the Phase 1 foundation and
the Phase 2 authentication: JSONB-structured articles, separate author profiles,
categories, tags, the draft/review/publish/archive workflow, PostgreSQL
full-text search, featured and trending discovery, and the React frontend wired
to these endpoints.

**Roles** — `reader` (default), `author` (writes their own articles), `editor`
and `admin` (review, publish, archive, feature, manage taxonomy). Roles are
always read from the server-side account, never from client input.

**How the browser authenticates**

1. `GET /api/v1/auth/csrf` — obtain a CSRF token (also set as a readable cookie).
2. `POST /api/v1/auth/signup` or `POST /api/v1/auth/signin` — the response sets
   `aether_access_token` and `aether_refresh_token` as HttpOnly cookies. Tokens
   are never returned in a JSON body.
3. Send `X-CSRF-Token` on every POST/PUT/PATCH/DELETE that carries the cookies.
4. On a 401 from an ordinary call, `POST /api/v1/auth/refresh` rotates the
   session and retries once.

**Scopes** — the access token lasts 15 minutes, the refresh session 7 days.

**Legacy paths** — the pre-refactor endpoints (`/posts`, `/users/me`,
`/register`, `/login`) remain available but are hidden from this document.
""".strip()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    logger.info(
        "starting application",
        extra={
            "method": "LIFESPAN",
            "path": settings.api_v1_prefix,
            "status_code": 0,
        },
    )
    yield
    engine.dispose()
    logger.info("application stopped")


def create_app() -> FastAPI:
    """Application factory — used by uvicorn, tests and tooling alike."""
    settings = get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        description=API_DESCRIPTION,
        version=settings.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        openapi_tags=OPENAPI_TAGS,
        lifespan=lifespan,
    )

    # Added first => innermost; CORS is added last so it also wraps the CSRF
    # rejection and error responses, which keeps browser error handling sane.
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(CsrfProtectionMiddleware, settings=settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,  # never "*": credentials are allowed
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Accept",
            REQUEST_ID_HEADER,
            settings.csrf_header_name,
        ],
        expose_headers=[REQUEST_ID_HEADER],
        max_age=600,
    )

    register_exception_handlers(app)

    app.include_router(system_router)
    app.include_router(api_router)

    return app


app = create_app()
