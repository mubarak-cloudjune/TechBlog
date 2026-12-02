"""Author profile APIs: creation flows, public shape, permissions, aggregates."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tests.content_helpers import (
    auth,
    create_article,
    make_user,
    publish,
    seed_catalog,
)

AUTHOR_FIELDS = {
    "id",
    "slug",
    "name",
    "initials",
    "role",
    "affiliation",
    "bio",
    "articlesCount",
    "totalReads",
    "followersCount",
    "socials",
}


@pytest.fixture()
def catalog() -> None:
    seed_catalog()


def test_editor_can_create_an_account_less_author(client: TestClient, catalog: None) -> None:
    editor = make_user(role="editor")

    response = client.post(
        "/api/v1/authors",
        json={
            "name": "Grace Hopper",
            "role": "Compiler Pioneer",
            "affiliation": "US Navy",
            "bio": "Coined debugging.",
            "socials": {"github": "https://github.com/grace"},
        },
        headers=auth(editor),
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert AUTHOR_FIELDS <= set(body)
    assert body["slug"] == "grace-hopper"
    assert body["initials"] == "GH"
    assert body["socials"] == {"github": "https://github.com/grace"}
    assert body["articlesCount"] == 0
    assert body["followersCount"] == 0
    # No account fields leak through the public profile.
    assert "email" not in body
    assert "userId" not in body
    assert "hashed_password" not in body


def test_author_role_can_onboard_themselves_once(client: TestClient) -> None:
    writer = make_user(role="author", name="Ada Lovelace")

    first = client.post("/api/v1/authors", json={"name": "Ada Lovelace"}, headers=auth(writer))
    assert first.status_code == 201, first.text
    assert first.json()["slug"] == "ada-lovelace"

    second = client.post("/api/v1/authors", json={"name": "Ada Again"}, headers=auth(writer))
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "AUTHOR_ALREADY_LINKED"


def test_reader_cannot_create_an_author_profile(client: TestClient) -> None:
    reader = make_user(role="reader")

    response = client.post("/api/v1/authors", json={"name": "Nobody"}, headers=auth(reader))

    assert response.status_code == 403


def test_author_cannot_attach_a_profile_to_another_account(client: TestClient) -> None:
    writer = make_user(role="author")
    other = make_user(role="author")

    response = client.post(
        "/api/v1/authors",
        json={"name": "Impostor", "userId": str(other.id)},
        headers=auth(writer),
    )

    assert response.status_code == 403


def test_duplicate_linked_account_is_rejected_by_the_editor_flow(
    client: TestClient,
) -> None:
    editor = make_user(role="editor")
    writer = make_user(role="author")

    created = client.post(
        "/api/v1/authors",
        json={"name": "Linked Writer", "userId": str(writer.id)},
        headers=auth(editor),
    )
    assert created.status_code == 201, created.text

    duplicate = client.post(
        "/api/v1/authors",
        json={"name": "Second Profile", "userId": str(writer.id)},
        headers=auth(editor),
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "AUTHOR_ALREADY_LINKED"


def test_author_list_is_paginated_with_aggregates(
    client: TestClient, catalog: None
) -> None:
    editor = make_user(role="editor")
    for name in ("Alice Writer", "Bob Writer", "Cara Writer"):
        client.post("/api/v1/authors", json={"name": name}, headers=auth(editor))

    page = client.get("/api/v1/authors", params={"page": 1, "pageSize": 2}).json()

    assert page["total"] == 3
    assert page["totalPages"] == 2
    assert len(page["items"]) == 2
    assert all(AUTHOR_FIELDS <= set(item) for item in page["items"])

    searched = client.get("/api/v1/authors", params={"search": "Cara"}).json()
    assert [item["name"] for item in searched["items"]] == ["Cara Writer"]


def test_author_detail_reports_published_article_counts(
    client: TestClient, catalog: None
) -> None:
    editor = make_user(role="editor")
    writer = make_user(role="author", name="Ada Lovelace")
    profile = client.post(
        "/api/v1/authors", json={"name": "Ada Lovelace"}, headers=auth(writer)
    ).json()

    draft = create_article(client, writer, title="Draft Only")
    assert client.get(f"/api/v1/authors/{profile['slug']}").json()["articlesCount"] == 0

    publish(client, draft["id"], editor)
    detail = client.get(f"/api/v1/authors/{profile['slug']}").json()
    assert detail["articlesCount"] == 1
    assert detail["totalReads"] == "0"


def test_author_article_listing_returns_only_published(
    client: TestClient, catalog: None
) -> None:
    editor = make_user(role="editor")
    writer = make_user(role="author", name="Ada Lovelace")
    profile = client.post(
        "/api/v1/authors", json={"name": "Ada Lovelace"}, headers=auth(writer)
    ).json()

    published = create_article(client, writer, title="Published Work")
    publish(client, published["id"], editor)
    create_article(client, writer, title="Still A Draft")

    listing = client.get(f"/api/v1/authors/{profile['slug']}/articles").json()

    assert listing["total"] == 1
    assert [item["title"] for item in listing["items"]] == ["Published Work"]


def test_author_updates_respect_ownership(client: TestClient) -> None:
    writer = make_user(role="author", name="Ada Lovelace")
    other = make_user(role="author", name="Charles Babbage")
    editor = make_user(role="editor")

    mine = client.post("/api/v1/authors", json={"name": "Ada Lovelace"}, headers=auth(writer)).json()
    theirs = client.post(
        "/api/v1/authors", json={"name": "Charles Babbage"}, headers=auth(other)
    ).json()

    updated = client.patch(
        f"/api/v1/authors/{mine['id']}",
        json={"bio": "Mathematician."},
        headers=auth(writer),
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["bio"] == "Mathematician."

    forbidden = client.patch(
        f"/api/v1/authors/{theirs['id']}",
        json={"bio": "Hijacked."},
        headers=auth(writer),
    )
    assert forbidden.status_code == 403

    edited_by_editor = client.patch(
        f"/api/v1/authors/{theirs['id']}",
        json={"affiliation": "Cambridge"},
        headers=auth(editor),
    )
    assert edited_by_editor.status_code == 200
    assert edited_by_editor.json()["affiliation"] == "Cambridge"


def test_author_slug_and_initials_update(client: TestClient) -> None:
    writer = make_user(role="author", name="Ada Lovelace")
    profile = client.post("/api/v1/authors", json={"name": "Ada Lovelace"}, headers=auth(writer)).json()

    renamed = client.patch(
        f"/api/v1/authors/{profile['id']}",
        json={"name": "Ada King", "slug": "ada-king"},
        headers=auth(writer),
    )
    assert renamed.status_code == 200
    assert renamed.json()["slug"] == "ada-king"
    assert renamed.json()["initials"] == "AK"


def test_duplicate_author_slug_conflicts(client: TestClient) -> None:
    editor = make_user(role="editor")
    first = client.post("/api/v1/authors", json={"name": "One"}, headers=auth(editor)).json()
    client.post("/api/v1/authors", json={"name": "Two"}, headers=auth(editor))

    response = client.patch(
        f"/api/v1/authors/{first['id']}", json={"slug": "two"}, headers=auth(editor)
    )

    assert response.status_code == 409


def test_invalid_social_link_is_rejected(client: TestClient) -> None:
    editor = make_user(role="editor")

    response = client.post(
        "/api/v1/authors",
        json={"name": "Bad Links", "socials": {"website": "javascript:alert(1)"}},
        headers=auth(editor),
    )

    assert response.status_code == 422


def test_user_association_cannot_be_changed_through_patch(client: TestClient) -> None:
    editor = make_user(role="editor")
    profile = client.post("/api/v1/authors", json={"name": "Fixed Owner"}, headers=auth(editor)).json()

    response = client.patch(
        f"/api/v1/authors/{profile['id']}",
        json={"userId": str(make_user(role="author").id)},
        headers=auth(editor),
    )

    assert response.status_code == 422


def test_unknown_author_is_404(client: TestClient) -> None:
    assert client.get("/api/v1/authors/nobody-here").status_code == 404
