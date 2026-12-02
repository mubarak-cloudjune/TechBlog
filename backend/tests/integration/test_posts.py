"""Post CRUD tests, including the partial-update regression."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import USER

POST = {
    "title": "Designing a Local-First Editor",
    "content": "Phase 1 article body.",
    "category": "web-development",
    "image_url": "https://example.com/cover.png",
}


def _create(client: TestClient, headers: dict[str, str], **overrides: object) -> dict:
    response = client.post("/api/v1/posts", json={**POST, **overrides}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def test_create_requires_authentication(client: TestClient) -> None:
    assert client.post("/api/v1/posts", json=POST).status_code == 401


def test_create_uses_the_authenticated_author(
    client: TestClient, auth_headers: dict[str, str], registered_user: dict
) -> None:
    body = _create(client, auth_headers)

    assert body["title"] == POST["title"]
    assert body["author_id"] == registered_user["id"]
    assert body["created_at"]


def test_title_longer_than_the_column_is_a_validation_error(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    response = client.post(
        "/api/v1/posts", json={**POST, "title": "x" * 250}, headers=auth_headers
    )

    assert response.status_code == 422


def test_list_and_read_posts_are_public(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    created = _create(client, auth_headers)

    listed = client.get("/api/v1/posts")
    assert listed.status_code == 200
    assert [post["id"] for post in listed.json()] == [created["id"]]

    single = client.get(f"/api/v1/posts/{created['id']}")
    assert single.status_code == 200
    assert single.json()["id"] == created["id"]


def test_missing_post_is_404(client: TestClient) -> None:
    response = client.get("/api/v1/posts/999999")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "RESOURCE_NOT_FOUND"


def test_non_integer_post_id_is_422(client: TestClient) -> None:
    assert client.get("/api/v1/posts/not-an-id").status_code == 422


def test_partial_update_does_not_overwrite_other_fields(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    created = _create(client, auth_headers)

    response = client.put(
        f"/api/v1/posts/{created['id']}",
        json={"category": "python"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["category"] == "python"
    # Regression: these used to be nulled because every field was assigned.
    assert body["title"] == POST["title"]
    assert body["content"] == POST["content"]
    assert body["image_url"] == POST["image_url"]


def test_full_update_applies_every_field(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    created = _create(client, auth_headers)

    response = client.put(
        f"/api/v1/posts/{created['id']}",
        json={"title": "New title", "content": "New body", "category": None, "image_url": None},
        headers=auth_headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "New title"
    assert body["category"] is None


def test_empty_update_is_a_no_op(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    created = _create(client, auth_headers)

    response = client.put(f"/api/v1/posts/{created['id']}", json={}, headers=auth_headers)

    assert response.status_code == 200
    assert response.json()["title"] == POST["title"]


def test_update_requires_authentication(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    created = _create(client, auth_headers)

    assert client.put(f"/api/v1/posts/{created['id']}", json={"title": "x"}).status_code == 401


def test_another_user_cannot_update_or_delete(
    client: TestClient, auth_headers: dict[str, str]
) -> None:
    created = _create(client, auth_headers)

    client.post(
        "/api/v1/auth/register",
        json={"username": "intruder", "email": "intruder@aetherjournal.dev", "password": "another-pass-123"},
    )
    token = client.post(
        "/api/v1/auth/login",
        json={"email": "intruder@aetherjournal.dev", "password": "another-pass-123"},
    ).json()["access_token"]
    intruder_headers = {"Authorization": f"Bearer {token}"}

    update = client.put(
        f"/api/v1/posts/{created['id']}", json={"title": "hijacked"}, headers=intruder_headers
    )
    delete = client.delete(f"/api/v1/posts/{created['id']}", headers=intruder_headers)

    # 404 (not 403) so the API does not confirm the post exists.
    assert update.status_code == 404
    assert delete.status_code == 404
    assert client.get(f"/api/v1/posts/{created['id']}").json()["title"] == POST["title"]


def test_delete_post(client: TestClient, auth_headers: dict[str, str]) -> None:
    created = _create(client, auth_headers)

    response = client.delete(f"/api/v1/posts/{created['id']}", headers=auth_headers)

    assert response.status_code == 200
    assert response.json() == {"message": "Post deleted successfully", "post_id": created["id"]}
    assert client.get(f"/api/v1/posts/{created['id']}").status_code == 404


def test_legacy_post_paths_still_work(
    client: TestClient, auth_headers: dict[str, str], registered_user: dict
) -> None:
    created = client.post("/posts", json=POST, headers=auth_headers)
    assert created.status_code == 201

    listed = client.get("/posts")
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    post_id = created.json()["id"]
    assert client.get(f"/posts/{post_id}").status_code == 200
    assert (
        client.put(f"/posts/{post_id}", json={"title": "Legacy update"}, headers=auth_headers).json()["title"]
        == "Legacy update"
    )
    assert client.delete(f"/posts/{post_id}", headers=auth_headers).status_code == 200
