"""Profile management: editable fields, protected fields, username uniqueness."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import USER, csrf_headers, signup


def test_profile_matches_the_auth_me_contract(client: TestClient, signed_up: dict) -> None:
    response = client.get("/api/v1/users/me")

    assert response.status_code == 200
    assert response.json() == client.get("/api/v1/auth/me").json()


def test_profile_requires_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/users/me").status_code == 401
    assert client.patch("/api/v1/users/me", json={"name": "Nope"}).status_code == 401


def test_name_can_be_updated(client: TestClient, signed_up: dict) -> None:
    response = client.patch(
        "/api/v1/users/me", json={"name": "Sameen Shaw"}, headers=csrf_headers(client)
    )

    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Sameen Shaw"
    assert body["initials"] == "SS"
    assert body["email"] == USER["email"]


def test_bio_and_username_can_be_updated(client: TestClient, signed_up: dict) -> None:
    response = client.patch(
        "/api/v1/users/me",
        json={"bio": "Reading distributed systems.", "username": "sameen_shaw"},
        headers=csrf_headers(client),
    )

    assert response.status_code == 200
    assert response.json()["bio"] == "Reading distributed systems."
    assert response.json()["username"] == "sameen_shaw"


def test_partial_update_keeps_other_fields(client: TestClient, signed_up: dict) -> None:
    client.patch(
        "/api/v1/users/me",
        json={"bio": "First bio", "username": "keeper"},
        headers=csrf_headers(client),
    )

    response = client.patch(
        "/api/v1/users/me", json={"name": "Renamed"}, headers=csrf_headers(client)
    )

    assert response.json()["name"] == "Renamed"
    assert response.json()["bio"] == "First bio"
    assert response.json()["username"] == "keeper"


def test_empty_update_is_a_no_op(client: TestClient, signed_up: dict) -> None:
    response = client.patch("/api/v1/users/me", json={}, headers=csrf_headers(client))

    assert response.status_code == 200
    assert response.json()["name"] == USER["name"]


def test_duplicate_username_conflicts(client: TestClient) -> None:
    signup(client, email="first@example.com")
    client.patch("/api/v1/users/me", json={"username": "taken"}, headers=csrf_headers(client))
    client.post("/api/v1/auth/logout", headers=csrf_headers(client))

    signup(client, name="Second", email="second@example.com")
    response = client.patch(
        "/api/v1/users/me", json={"username": "taken"}, headers=csrf_headers(client)
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "USERNAME_TAKEN"


def test_invalid_username_is_rejected(client: TestClient, signed_up: dict) -> None:
    response = client.patch(
        "/api/v1/users/me", json={"username": "not valid!"}, headers=csrf_headers(client)
    )

    assert response.status_code == 422


def test_too_short_name_is_rejected(client: TestClient, signed_up: dict) -> None:
    response = client.patch(
        "/api/v1/users/me", json={"name": "X"}, headers=csrf_headers(client)
    )

    assert response.status_code == 422


def test_role_cannot_be_changed(client: TestClient, signed_up: dict) -> None:
    response = client.patch(
        "/api/v1/users/me", json={"role": "admin"}, headers=csrf_headers(client)
    )

    assert response.status_code == 422
    assert client.get("/api/v1/users/me").json()["role"] == "reader"


def test_verification_status_cannot_be_changed(client: TestClient, signed_up: dict) -> None:
    response = client.patch(
        "/api/v1/users/me", json={"emailVerified": True}, headers=csrf_headers(client)
    )

    assert response.status_code == 422
    assert client.get("/api/v1/users/me").json()["emailVerified"] is False


def test_email_and_id_cannot_be_changed(client: TestClient, signed_up: dict) -> None:
    email_attempt = client.patch(
        "/api/v1/users/me", json={"email": "hijack@example.com"}, headers=csrf_headers(client)
    )
    id_attempt = client.patch(
        "/api/v1/users/me",
        json={"id": "00000000-0000-4000-8000-000000000000"},
        headers=csrf_headers(client),
    )

    assert email_attempt.status_code == 422
    assert id_attempt.status_code == 422
    assert client.get("/api/v1/users/me").json()["email"] == USER["email"]


def test_profile_response_never_contains_password_material(
    client: TestClient, signed_up: dict
) -> None:
    response = client.get("/api/v1/users/me")

    assert "hashed_password" not in response.text
    assert "hashedPassword" not in response.text
