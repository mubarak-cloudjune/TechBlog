"""Bookmark APIs: create, duplicate prevention, removal, listing and isolation."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tests.content_helpers import (
    auth,
    make_author,
    make_user,
    published_article,
    seed_catalog,
)


@pytest.fixture()
def catalog() -> None:
    seed_catalog()


@pytest.fixture()
def author_user():
    user = make_user(role="author", name="Ada Lovelace")
    make_author(user, name="Ada Lovelace")
    return user


@pytest.fixture()
def editor():
    return make_user(role="editor", name="Editorial Desk")


@pytest.fixture()
def article(client: TestClient, catalog: None, author_user, editor) -> dict:
    return published_article(client, author_user, editor)


def test_bookmark_requires_authentication(client: TestClient, article) -> None:
    response = client.post(f"/api/v1/articles/{article['id']}/bookmark")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"


def test_bookmark_article(client: TestClient, article) -> None:
    reader = make_user(name="Reader One")

    response = client.post(
        f"/api/v1/articles/{article['id']}/bookmark", headers=auth(reader)
    )

    assert response.status_code == 200, response.text
    assert response.json() == {
        "message": "Article bookmarked successfully",
        "bookmarked": True,
        "articleId": article["id"],
    }


def test_duplicate_bookmark_is_idempotent(client: TestClient, article) -> None:
    reader = make_user()
    for _ in range(3):
        response = client.post(
            f"/api/v1/articles/{article['id']}/bookmark", headers=auth(reader)
        )
        assert response.status_code == 200
        assert response.json()["bookmarked"] is True

    shelf = client.get("/api/v1/users/me/bookmarks", headers=auth(reader)).json()
    assert shelf["total"] == 1


def test_remove_bookmark_is_safe_to_repeat(client: TestClient, article) -> None:
    reader = make_user()
    headers = auth(reader)
    client.post(f"/api/v1/articles/{article['id']}/bookmark", headers=headers)

    first = client.delete(
        f"/api/v1/articles/{article['id']}/bookmark", headers=headers
    )
    second = client.delete(
        f"/api/v1/articles/{article['id']}/bookmark", headers=headers
    )

    assert first.status_code == 200
    assert first.json()["bookmarked"] is False
    assert second.status_code == 200
    assert client.get("/api/v1/users/me/bookmarks", headers=headers).json()["total"] == 0


def test_bookmarks_list_matches_the_article_contract_and_newest_first(
    client: TestClient, catalog: None, author_user, editor
) -> None:
    first = published_article(client, author_user, editor, title="First Saved")
    second = published_article(client, author_user, editor, title="Second Saved")
    reader = make_user()

    client.post(f"/api/v1/articles/{first['id']}/bookmark", headers=auth(reader))
    client.post(f"/api/v1/articles/{second['id']}/bookmark", headers=auth(reader))

    body = client.get(
        "/api/v1/users/me/bookmarks", params={"page": 1, "pageSize": 1}, headers=auth(reader)
    ).json()

    assert body["total"] == 2
    assert body["totalPages"] == 2
    assert body["pageSize"] == 1
    assert body["items"][0]["id"] == second["id"]
    assert {"id", "slug", "title", "category", "author", "likesCount", "sections"} <= set(
        body["items"][0]
    )
    assert body["items"][0]["author"]["name"] == "Ada Lovelace"


def test_bookmark_list_supports_oldest_sort(
    client: TestClient, article, author_user, editor
) -> None:
    reader = make_user()
    other = published_article(client, author_user, editor, title="Older Bookmark")
    client.post(f"/api/v1/articles/{article['id']}/bookmark", headers=auth(reader))
    client.post(f"/api/v1/articles/{other['id']}/bookmark", headers=auth(reader))

    oldest = client.get(
        "/api/v1/users/me/bookmarks", params={"sort": "oldest"}, headers=auth(reader)
    ).json()
    assert oldest["items"][0]["id"] == article["id"]

    assert (
        client.get(
            "/api/v1/users/me/bookmarks", params={"sort": "nonsense"}, headers=auth(reader)
        ).status_code
        == 422
    )


def test_bookmarking_an_invisible_article_is_404(
    client: TestClient, catalog: None, author_user
) -> None:
    from tests.content_helpers import create_article

    draft = create_article(client, author_user, title="Unpublished")
    reader = make_user()

    response = client.post(
        f"/api/v1/articles/{draft['id']}/bookmark", headers=auth(reader)
    )
    unknown = client.post(
        "/api/v1/articles/00000000-0000-0000-0000-000000000000/bookmark",
        headers=auth(reader),
    )

    assert response.status_code == 404
    assert unknown.status_code == 404


def test_bookmarks_are_isolated_between_users(client: TestClient, article) -> None:
    alice = make_user(name="Alice")
    bob = make_user(name="Bob")

    client.post(f"/api/v1/articles/{article['id']}/bookmark", headers=auth(alice))

    assert client.get("/api/v1/users/me/bookmarks", headers=auth(bob)).json()["total"] == 0

    # Bob deleting the same article must not touch Alice's bookmark.
    client.delete(f"/api/v1/articles/{article['id']}/bookmark", headers=auth(bob))
    assert client.get("/api/v1/users/me/bookmarks", headers=auth(alice)).json()["total"] == 1


def test_archived_article_drops_out_of_the_bookmark_list(
    client: TestClient, article, editor
) -> None:
    reader = make_user()
    client.post(f"/api/v1/articles/{article['id']}/bookmark", headers=auth(reader))

    client.post(f"/api/v1/articles/{article['id']}/archive", headers=auth(editor))

    assert client.get("/api/v1/users/me/bookmarks", headers=auth(reader)).json()["total"] == 0
