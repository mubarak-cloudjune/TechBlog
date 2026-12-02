"""Sign-in: credential checks, account status and session cookies."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.database.connection import engine
from tests.conftest import USER, bootstrap_csrf, csrf_headers, signin, signup


def test_signin_returns_the_sanitized_profile(client: TestClient, signed_up: dict) -> None:
    client.post("/api/v1/auth/logout", headers=csrf_headers(client))

    response = signin(client)

    assert response.status_code == 200
    body = response.json()
    assert body["message"] == "Signed in"
    assert body["user"]["email"] == USER["email"]
    assert body["user"]["initials"] == "EL"
    assert "access_token" not in body
    assert "refreshToken" not in str(body)
    assert client.cookies.get("aether_access_token")
    assert client.cookies.get("aether_refresh_token")


def test_signin_with_a_wrong_password_is_401(client: TestClient, signed_up: dict) -> None:
    response = signin(client, password="wrong-password-9")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_CREDENTIALS"
    assert response.json()["message"] == "Invalid email or password"
    # A failed sign-in must not issue fresh auth cookies.
    assert "set-cookie" not in response.headers


def test_unknown_account_matches_the_wrong_password_response(client: TestClient) -> None:
    unknown = signin(client, email="nobody@example.com", password="whatever-123")
    signup(client)
    client.post("/api/v1/auth/logout", headers=csrf_headers(client))
    wrong = signin(client, password="whatever-123")

    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json()


def test_inactive_account_cannot_sign_in(client: TestClient, signed_up: dict) -> None:
    with engine.begin() as connection:
        connection.execute(text("UPDATE users SET is_active = false"))

    response = signin(client)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "ACCOUNT_INACTIVE"


def test_inactive_account_cannot_use_an_existing_access_token(
    client: TestClient, signed_up: dict
) -> None:
    with engine.begin() as connection:
        connection.execute(text("UPDATE users SET is_active = false"))

    assert client.get("/api/v1/auth/me").status_code == 401


def test_signin_is_rate_limited_per_email(client: TestClient, signed_up: dict) -> None:
    bootstrap_csrf(client)
    for _ in range(10):
        client.post(
            "/api/v1/auth/signin",
            json={"email": USER["email"], "password": "wrong-password-9"},
            headers=csrf_headers(client),
        )

    blocked = signin(client, password="wrong-password-9")

    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "RATE_LIMITED"
