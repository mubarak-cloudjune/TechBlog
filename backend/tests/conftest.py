"""Test fixtures.

Environment variables are set *before* any application module is imported,
because settings and the engine are created at import time. The suite always
runs against an isolated temporary SQLite file, never a real PostgreSQL database
and never a real mailbox.
"""

from __future__ import annotations

import os
import tempfile

# A file-based SQLite database: an in-memory one would be destroyed whenever
# the application lifespan disposes the engine between tests.
_db_fd, _db_path = tempfile.mkstemp(prefix="aether-test-", suffix=".db")
os.close(_db_fd)

# A throwaway mailbox directory so the development email adapter has somewhere
# to write without touching the developer's real outbox.
_mail_dir = tempfile.mkdtemp(prefix="aether-mail-")

os.environ["DATABASE_URL"] = f"sqlite+pysqlite:///{_db_path}"
os.environ["SECRET_KEY"] = "test-secret-key-for-the-test-suite-only"
os.environ["ENVIRONMENT"] = "test"
os.environ["FRONTEND_URL"] = "http://localhost:5173"
os.environ["LOG_LEVEL"] = "WARNING"
os.environ["EMAIL_BACKEND"] = "file"
os.environ["DEV_MAIL_DIR"] = _mail_dir
# Development-style code exposure is exercised by dedicated tests that set it
# explicitly; the default suite asserts the production behaviour (no codes).
os.environ["EXPOSE_DEV_CODES"] = "false"
os.environ["EMBEDDING_ENABLED"] = "false"
os.environ["RESEND_VERIFICATION_COOLDOWN_SECONDS"] = "0"

from collections.abc import Iterator  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

import app.models  # noqa: F401,E402  (registers models on Base.metadata)
from app.core.ratelimit import limiter  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.connection import engine  # noqa: E402
from app.main import app  # noqa: E402

USER = {
    "name": "Elena Lin",
    "email": "elena@aetherjournal.dev",
    "password": "correct-horse-battery-9",
}

# Phase 1 contract, still served by the deprecated endpoints.
LEGACY_USER = {
    "username": "elena_lin",
    "email": "elena@aetherjournal.dev",
    "password": "correct-horse-battery-9",
}

_TABLES_IN_DELETE_ORDER = (
    "password_reset_tokens",
    "email_verification_tokens",
    "auth_sessions",
    # Phase 4 reader interactions, before the content/account tables they point at.
    "likes",
    "bookmarks",
    "reading_history",
    "author_followers",
    "user_topics",
    "topics",
    "contact_messages",
    "article_embeddings",
    "newsletter_subscriptions",
    "article_tags",
    "articles",
    "tags",
    "authors",
    "categories",
    "posts",
    "users",
)


@pytest.fixture(scope="session", autouse=True)
def _schema() -> Iterator[None]:
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    if os.path.exists(_db_path):
        os.remove(_db_path)


def _clear_outbox() -> None:
    """Empty the development mailbox file so each test sees only its own mail."""
    path = Path(_mail_dir) / "outbox.jsonl"
    if path.exists():
        path.unlink()


@pytest.fixture(autouse=True)
def _clean_state() -> Iterator[None]:
    """Empty every table, the mailbox, and the rate-limit counters between tests."""
    limiter.reset()
    _clear_outbox()
    yield
    limiter.reset()
    _clear_outbox()
    with engine.begin() as connection:
        for table in _TABLES_IN_DELETE_ORDER:
            connection.execute(text(f"DELETE FROM {table}"))


@pytest.fixture()
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


# --- Authentication helpers ---------------------------------------------------


def csrf_headers(client: TestClient) -> dict[str, str]:
    """Return the CSRF header for the token currently in the client's cookie jar.

    The SPA reads the same cookie from `document.cookie`; here we mirror it.
    """
    token = client.cookies.get("aether_csrf_token")
    assert token, "no aether_csrf_token cookie; call GET /api/v1/auth/csrf first"
    return {"X-CSRF-Token": token}


def bootstrap_csrf(client: TestClient) -> dict[str, str]:
    response = client.get("/api/v1/auth/csrf")
    assert response.status_code == 200, response.text
    return {"X-CSRF-Token": response.json()["csrfToken"]}


def signup(
    client: TestClient,
    *,
    name: str = USER["name"],
    email: str = USER["email"],
    password: str = USER["password"],
):
    """POST /auth/signup with a valid CSRF token. Returns the raw response."""
    bootstrap_csrf(client)
    return client.post(
        "/api/v1/auth/signup",
        json={"name": name, "email": email, "password": password},
        headers=csrf_headers(client),
    )


def signin(
    client: TestClient, email: str = USER["email"], password: str = USER["password"]
):
    """POST /auth/signin with a valid CSRF token. Returns the raw response."""
    bootstrap_csrf(client)
    return client.post(
        "/api/v1/auth/signin",
        json={"email": email, "password": password},
        headers=csrf_headers(client),
    )


@pytest.fixture()
def signed_up(client: TestClient) -> dict[str, object]:
    """Sign a user up through the cookie flow and return the response body."""
    response = signup(client)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture()
def signed_in(client: TestClient) -> dict[str, object]:
    """Sign in through the cookie flow, leaving the cookies in the client jar."""
    signup(client)
    response = signin(client)
    assert response.status_code == 200, response.text
    return response.json()


# --- Phase 1 fixtures (bearer flow) ------------------------------------------


@pytest.fixture()
def registered_user(client: TestClient) -> dict[str, object]:
    response = client.post("/api/v1/auth/register", json=LEGACY_USER)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture()
def auth_headers(client: TestClient, registered_user: dict[str, object]) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": LEGACY_USER["email"], "password": LEGACY_USER["password"]},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


# --- Mailbox helper -----------------------------------------------------------


@pytest.fixture()
def outbox():
    """Read the development mailbox written by the file email adapter."""
    import json

    path = Path(_mail_dir) / "outbox.jsonl"

    def read() -> list[dict[str, object]]:
        if not path.exists():
            return []
        with path.open(encoding="utf-8") as handle:
            return [json.loads(line) for line in handle if line.strip()]

    return read
