"""Cookie sessions: /auth/me, refresh rotation, reuse detection, logout, devices."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.security import create_access_token
from app.database.connection import engine
from app.main import app
from tests.conftest import USER, bootstrap_csrf, csrf_headers, signin, signup


def _refresh(client: TestClient):
    return client.post("/api/v1/auth/refresh", headers=csrf_headers(client))


def _replace_cookie(client: TestClient, name: str, value: str, *, path: str) -> None:
    """Replace a cookie regardless of the domain httpx stored it under."""
    for cookie in list(client.cookies.jar):
        if cookie.name == name:
            client.cookies.jar.clear(cookie.domain, cookie.path, cookie.name)
    client.cookies.set(name, value, path=path)


def test_me_requires_a_session(client: TestClient) -> None:
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_me_reads_the_access_cookie(client: TestClient, signed_up: dict) -> None:
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 200
    assert response.json()["id"] == signed_up["user"]["id"]
    assert response.json()["emailVerified"] is False


def test_me_rejects_an_expired_access_token(client: TestClient, signed_up: dict) -> None:
    expired = create_access_token(
        subject=signed_up["user"]["id"], expires_delta=timedelta(seconds=-5)
    )
    _replace_cookie(client, "aether_access_token", expired, path="/")

    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "TOKEN_INVALID"


def test_me_rejects_a_forged_token(client: TestClient) -> None:
    client.cookies.set("aether_access_token", "not-a-jwt", path="/")

    assert client.get("/api/v1/auth/me").status_code == 401


def test_refresh_rotates_the_refresh_token(client: TestClient, signed_up: dict) -> None:
    original = client.cookies.get("aether_refresh_token")
    assert original

    response = _refresh(client)

    assert response.status_code == 200
    rotated = client.cookies.get("aether_refresh_token")
    assert rotated and rotated != original
    # A new access cookie is issued as well.
    assert client.get("/api/v1/auth/me").status_code == 200


def test_replaying_a_rotated_refresh_token_revokes_every_session(
    client: TestClient, signed_up: dict
) -> None:
    stale = client.cookies.get("aether_refresh_token")
    fresh = _refresh(client).status_code
    assert fresh == 200
    newest = client.cookies.get("aether_refresh_token")
    assert newest != stale

    _replace_cookie(client, "aether_refresh_token", stale, path="/api/v1/auth")
    replay = _refresh(client)

    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "REFRESH_TOKEN_REUSED"

    # Theft detected: the legitimate token is revoked too.
    _replace_cookie(client, "aether_refresh_token", newest, path="/api/v1/auth")
    assert _refresh(client).status_code == 401


def test_refresh_without_a_cookie_is_401(client: TestClient) -> None:
    bootstrap_csrf(client)

    response = client.post("/api/v1/auth/refresh", headers=csrf_headers(client))

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "SESSION_EXPIRED"


def test_expired_refresh_session_cannot_refresh(
    client: TestClient, signed_up: dict
) -> None:
    with engine.begin() as connection:
        past = datetime.now(timezone.utc) - timedelta(days=1)
        connection.execute(
            text("UPDATE auth_sessions SET expires_at = :past"),
            {"past": past.strftime("%Y-%m-%d %H:%M:%S.%f")},
        )

    response = _refresh(client)

    assert response.status_code == 401


def test_logout_revokes_the_session_and_clears_cookies(
    client: TestClient, signed_up: dict
) -> None:
    stale = client.cookies.get("aether_refresh_token")

    response = client.post("/api/v1/auth/logout", headers=csrf_headers(client))

    assert response.status_code == 200
    assert response.json()["message"] == "Signed out"
    assert not client.cookies.get("aether_access_token")
    assert not client.cookies.get("aether_refresh_token")

    # The revoked token cannot be replayed even if a client kept a copy.
    bootstrap_csrf(client)
    client.cookies.set("aether_refresh_token", stale, path="/api/v1/auth")
    assert _refresh(client).status_code == 401


def test_repeated_logout_is_safe(client: TestClient, signed_up: dict) -> None:
    assert client.post("/api/v1/auth/logout", headers=csrf_headers(client)).status_code == 200
    assert client.post("/api/v1/auth/logout").status_code == 200


def test_logout_all_revokes_every_device(client: TestClient) -> None:
    signup(client)
    first_device_token = client.cookies.get("aether_refresh_token")

    bootstrap_csrf(client)
    assert signin(client).status_code == 200

    response = client.post("/api/v1/auth/logout-all", headers=csrf_headers(client))

    assert response.status_code == 200
    assert "2 session" in response.json()["message"]

    bootstrap_csrf(client)
    client.cookies.set("aether_refresh_token", first_device_token, path="/api/v1/auth")
    assert _refresh(client).status_code == 401


def test_session_list_exposes_metadata_only(client: TestClient) -> None:
    signup(client)
    bootstrap_csrf(client)
    signin(client)

    response = client.get("/api/v1/users/me/sessions")

    assert response.status_code == 200
    sessions = response.json()["sessions"]
    assert len(sessions) == 2
    first = sessions[0]
    assert set(first) == {"id", "createdAt", "lastUsedAt", "expiresAt", "userAgent"}
    assert "refresh_token_hash" not in response.text
    assert "token" not in first


def test_revoking_one_session_keeps_the_others(client: TestClient) -> None:
    signup(client)
    bootstrap_csrf(client)
    signin(client)

    sessions = client.get("/api/v1/users/me/sessions").json()["sessions"]
    oldest = sessions[-1]

    deleted = client.delete(
        f"/api/v1/users/me/sessions/{oldest['id']}", headers=csrf_headers(client)
    )

    assert deleted.status_code == 200
    remaining = client.get("/api/v1/users/me/sessions").json()["sessions"]
    assert [session["id"] for session in remaining] == [sessions[0]["id"]]


def test_cannot_revoke_another_users_session(client: TestClient, signed_up: dict) -> None:
    victim_session = client.get("/api/v1/users/me/sessions").json()["sessions"][0]

    with TestClient(app) as intruder:
        signup(intruder, name="Intruder", email="intruder@example.com")
        response = intruder.delete(
            f"/api/v1/users/me/sessions/{victim_session['id']}",
            headers=csrf_headers(intruder),
        )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "RESOURCE_NOT_FOUND"


def test_unknown_session_id_is_404(client: TestClient, signed_up: dict) -> None:
    response = client.delete(
        "/api/v1/users/me/sessions/00000000-0000-4000-8000-000000000000",
        headers=csrf_headers(client),
    )

    assert response.status_code == 404


def test_malformed_session_id_is_422(client: TestClient, signed_up: dict) -> None:
    response = client.delete(
        "/api/v1/users/me/sessions/not-a-uuid", headers=csrf_headers(client)
    )

    assert response.status_code == 422


def test_an_access_token_cannot_be_used_as_a_refresh_token(
    client: TestClient, signed_up: dict
) -> None:
    access = client.cookies.get("aether_access_token")

    assert access is not None
    _replace_cookie(client, "aether_refresh_token", access, path="/api/v1/auth")

    assert _refresh(client).status_code == 401


def test_login_sessions_do_not_leak_into_other_clients(client: TestClient, signed_up: dict) -> None:
    with TestClient(app) as other:
        assert other.get("/api/v1/auth/me").status_code == 401
        # A fresh sign-in for the same account works from the second browser.
        response = signin(other, email=USER["email"], password=USER["password"])
        assert response.status_code == 200
