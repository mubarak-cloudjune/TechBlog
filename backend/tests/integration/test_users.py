"""Current-user endpoint tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import USER


def test_current_user_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/users/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_invalid_token_is_rejected(client: TestClient) -> None:
    response = client.get(
        "/api/v1/users/me", headers={"Authorization": "Bearer not-a-real-token"}
    )

    assert response.status_code == 401
    assert response.json()["message"] == "Invalid or expired token"


def test_current_user_returns_profile(
    client: TestClient, auth_headers: dict[str, str], registered_user: dict
) -> None:
    response = client.get("/api/v1/users/me", headers=auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["email"] == USER["email"]
    assert body["id"] == registered_user["id"]
    assert "hashed_password" not in body


def test_legacy_current_user_path(client: TestClient, auth_headers: dict[str, str]) -> None:
    assert client.get("/users/me", headers=auth_headers).status_code == 200
