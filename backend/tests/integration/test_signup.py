"""Signup: contract, password policy, duplicates and cookie issuance."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.database.connection import engine
from tests.conftest import USER, bootstrap_csrf, csrf_headers, signup


def test_signup_creates_a_reader_and_signs_them_in(
    client: TestClient, signed_up: dict
) -> None:
    user = signed_up["user"]

    assert signed_up["message"] == "Account created"
    assert user["email"] == USER["email"]
    assert user["name"] == USER["name"]
    assert user["initials"] == "EL"
    assert user["role"] == "reader"
    assert user["emailVerified"] is False
    assert user["joinedAt"]
    assert user["newsletterSubscribed"] is False
    assert user["username"] is None
    assert isinstance(user["id"], str) and len(user["id"]) == 36

    # Signed in immediately: the cookie is already usable.
    assert client.get("/api/v1/auth/me").json()["email"] == USER["email"]


def test_signup_never_returns_tokens(client: TestClient, signed_up: dict) -> None:
    body = str(signed_up)

    assert "access_token" not in signed_up
    assert "refresh_token" not in signed_up
    assert "accessToken" not in body
    assert "refreshToken" not in body
    # Codes are only exposed in development; the test suite runs as `test`.
    assert signed_up["devCode"] is None


def test_signup_sets_httponly_session_cookies(client: TestClient) -> None:
    bootstrap_csrf(client)
    response = client.post(
        "/api/v1/auth/signup",
        json={"name": "Sameen", "email": "sameen@example.com", "password": "strong-password-1"},
        headers=csrf_headers(client),
    )

    set_cookies = response.headers.get_list("set-cookie")
    access = next(header for header in set_cookies if header.startswith("aether_access_token="))
    refresh = next(header for header in set_cookies if header.startswith("aether_refresh_token="))
    csrf_cookie = next(header for header in set_cookies if header.startswith("aether_csrf_token="))

    assert "HttpOnly" in access
    assert "Path=/" in access
    assert "SameSite=lax" in access
    # Local development runs over plain HTTP, so `Secure` is off here. It is
    # forced on in production (`Settings.secure_cookies`).
    assert "Secure" not in access

    assert "HttpOnly" in refresh
    assert "Path=/api/v1/auth" in refresh
    assert "Max-Age=604800" in refresh

    # The CSRF cookie must be readable by the SPA, so it is explicitly not HttpOnly.
    assert "HttpOnly" not in csrf_cookie


def test_signup_hashes_the_password_and_stores_no_plaintext(client: TestClient) -> None:
    signup(client)

    with engine.begin() as connection:
        row = connection.execute(
            text("SELECT hashed_password, role, email_verified, is_active FROM users")
        ).one()

    assert row[0] != USER["password"]
    assert row[0].startswith("$argon2")
    assert row[1] == "reader"
    assert row[2] in (0, False)
    assert row[3] in (1, True)


def test_duplicate_email_is_rejected(client: TestClient) -> None:
    signup(client)

    response = signup(client, name="Someone Else")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EMAIL_TAKEN"


def test_invalid_email_is_a_validation_error(client: TestClient) -> None:
    response = signup(client, email="not-an-email")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_short_password_is_rejected(client: TestClient) -> None:
    response = signup(client, password="Ab1")

    assert response.status_code == 422


def test_password_without_a_number_is_rejected(client: TestClient) -> None:
    response = signup(client, password="onlylettershere")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "WEAK_PASSWORD"


def test_password_equal_to_the_email_is_rejected(client: TestClient) -> None:
    response = signup(client, email="reader1@example.com", password="reader1@example.com")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "WEAK_PASSWORD"


def test_signup_rate_limit_returns_429(client: TestClient) -> None:
    for index in range(5):
        response = signup(client, email=f"reader{index}@example.com")
        assert response.status_code == 201, response.text

    blocked = signup(client, email="reader-blocked@example.com")

    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "RATE_LIMITED"
    assert blocked.headers["retry-after"]
