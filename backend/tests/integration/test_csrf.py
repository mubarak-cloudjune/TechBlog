"""CSRF protection: double-submit token and origin validation."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import USER, bootstrap_csrf, csrf_headers, signup


def test_csrf_endpoint_returns_and_stores_a_token(client: TestClient) -> None:
    response = client.get("/api/v1/auth/csrf")

    assert response.status_code == 200
    token = response.json()["csrfToken"]
    assert len(token) >= 32
    assert client.cookies.get("aether_csrf_token") == token


def test_unsafe_request_without_a_csrf_header_is_rejected(
    client: TestClient, signed_up: dict
) -> None:
    response = client.patch("/api/v1/users/me", json={"name": "New Name"})

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "CSRF_TOKEN_MISSING"
    assert response.json()["message"] == response.json()["error"]["message"]


def test_unsafe_request_with_a_mismatched_token_is_rejected(
    client: TestClient, signed_up: dict
) -> None:
    response = client.patch(
        "/api/v1/users/me",
        json={"name": "New Name"},
        headers={"X-CSRF-Token": "a" * 32},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "CSRF_TOKEN_INVALID"


def test_unsafe_request_with_a_valid_token_succeeds(
    client: TestClient, signed_up: dict
) -> None:
    response = client.patch(
        "/api/v1/users/me", json={"name": "New Name"}, headers=csrf_headers(client)
    )

    assert response.status_code == 200
    assert response.json()["name"] == "New Name"


def test_safe_requests_do_not_need_a_csrf_token(client: TestClient, signed_up: dict) -> None:
    assert client.get("/api/v1/users/me").status_code == 200
    assert client.get("/api/v1/users/me/sessions").status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200


def test_foreign_origin_is_rejected_even_with_a_valid_token(
    client: TestClient, signed_up: dict
) -> None:
    headers = {**csrf_headers(client), "Origin": "http://evil.example.com"}

    response = client.patch("/api/v1/users/me", json={"name": "Hijacked"}, headers=headers)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "CSRF_ORIGIN_REJECTED"


def test_configured_origin_is_accepted(client: TestClient, signed_up: dict) -> None:
    headers = {**csrf_headers(client), "Origin": "http://localhost:5173"}

    response = client.patch("/api/v1/users/me", json={"name": "Sameen"}, headers=headers)

    assert response.status_code == 200


def test_bearer_requests_are_not_csrf_checked(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    """Bearer tokens are not ambient credentials, so CSRF does not apply."""
    response = client.post(
        "/api/v1/posts", json={"title": "Token-based", "content": "body"}, headers=auth_headers
    )

    assert response.status_code == 201


def test_csrf_token_rotates_on_signin(client: TestClient, signed_up: dict) -> None:
    first = client.cookies.get("aether_csrf_token")
    bootstrap_csrf(client)
    before = client.cookies.get("aether_csrf_token")

    client.post(
        "/api/v1/auth/signin",
        json={"email": USER["email"], "password": USER["password"]},
        headers=csrf_headers(client),
    )

    after = client.cookies.get("aether_csrf_token")
    assert first and before and after
    assert after != before
    # The refreshed token still authorizes the next unsafe request.
    assert client.patch(
        "/api/v1/users/me", json={"bio": "hello"}, headers=csrf_headers(client)
    ).status_code == 200


def test_signup_without_any_session_cookie_does_not_need_a_token(
    client: TestClient,
) -> None:
    """No ambient credentials exist yet, so there is nothing to forge."""
    response = client.post(
        "/api/v1/auth/signup",
        json={"name": "Direct", "email": "direct@example.com", "password": "strong-password-1"},
    )

    assert response.status_code == 201


def test_signup_does_not_accept_a_foreign_origin(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/signup",
        json={"name": "Direct", "email": "direct@example.com", "password": "strong-password-1"},
        headers={"Origin": "http://evil.example.com"},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "CSRF_ORIGIN_REJECTED"


def test_csrf_rejection_is_cors_visible_for_allowed_origins(
    client: TestClient, signed_up: dict
) -> None:
    response = client.patch(
        "/api/v1/users/me",
        json={"name": "x"},
        headers={"Origin": "http://localhost:5173", "X-CSRF-Token": "nope"},
    )

    assert response.status_code == 403
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
