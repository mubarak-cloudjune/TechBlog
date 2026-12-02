"""Registration and login tests (versioned and legacy paths)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import LEGACY_USER

USER = LEGACY_USER


def test_register_returns_public_user_only(client: TestClient) -> None:
    response = client.post("/api/v1/auth/register", json=USER)

    assert response.status_code == 201
    body = response.json()
    assert body["username"] == USER["username"]
    assert body["email"] == USER["email"]
    assert "hashed_password" not in body
    assert "password" not in body


def test_duplicate_username_conflicts(client: TestClient) -> None:
    client.post("/api/v1/auth/register", json=USER)

    response = client.post(
        "/api/v1/auth/register",
        json={**USER, "email": "other@aetherjournal.dev"},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "USERNAME_TAKEN"


def test_duplicate_email_conflicts(client: TestClient) -> None:
    client.post("/api/v1/auth/register", json=USER)

    response = client.post(
        "/api/v1/auth/register",
        json={**USER, "username": "another_handle"},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EMAIL_TAKEN"


def test_invalid_email_is_a_validation_error(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={**USER, "email": "not-an-email"},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"
    assert response.json()["error"]["details"]


def test_short_password_is_rejected(client: TestClient) -> None:
    response = client.post("/api/v1/auth/register", json={**USER, "password": "short"})

    assert response.status_code == 422


def test_username_longer_than_column_is_rejected_not_500(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={**USER, "username": "x" * 60},
    )

    assert response.status_code == 422


def test_login_returns_bearer_token(client: TestClient, registered_user: dict) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": USER["email"], "password": USER["password"]},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["message"] == "Login successful"
    assert body["access_token"]


def test_login_with_wrong_password_is_401(client: TestClient, registered_user: dict) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": USER["email"], "password": "not-the-password"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["message"] == "Invalid email or password"


def test_login_with_unknown_email_matches_wrong_password_response(
    client: TestClient, registered_user: dict
) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@aetherjournal.dev", "password": "whatever-123"},
    )

    assert response.status_code == 401
    assert response.json()["message"] == "Invalid email or password"


def test_legacy_register_and_login_still_work(client: TestClient) -> None:
    registered = client.post("/register", json=USER)
    assert registered.status_code == 201

    logged_in = client.post(
        "/login",
        json={"email": USER["email"], "password": USER["password"]},
    )
    assert logged_in.status_code == 200
    assert logged_in.json()["access_token"]
