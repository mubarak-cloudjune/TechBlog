"""Like APIs: idempotency, counter consistency, status visibility and isolation."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from tests.content_helpers import (
    auth,
    create_article,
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


def test_like_requires_authentication(client: TestClient, article) -> None:
    assert client.post(f"/api/v1/articles/{article['id']}/like").status_code == 401


def test_like_and_unlike_maintain_the_counter(client: TestClient, article) -> None:
    reader = make_user()
    headers = auth(reader)

    liked = client.post(f"/api/v1/articles/{article['id']}/like", headers=headers)
    assert liked.status_code == 200, liked.text
    assert liked.json() == {
        "articleId": article["id"],
        "liked": True,
        "likesCount": 1,
    }

    unliked = client.delete(f"/api/v1/articles/{article['id']}/like", headers=headers)
    assert unliked.status_code == 200
    assert unliked.json()["liked"] is False
    assert unliked.json()["likesCount"] == 0


def test_duplicate_like_is_idempotent(client: TestClient, article) -> None:
    reader = make_user()
    headers = auth(reader)

    for _ in range(3):
        response = client.post(f"/api/v1/articles/{article['id']}/like", headers=headers)
        assert response.status_code == 200
        assert response.json()["likesCount"] == 1

    # The public article payload agrees with the like records.
    public = client.get(f"/api/v1/articles/{article['slug']}").json()
    assert public["likesCount"] == 1


def test_repeated_unlike_is_safe(client: TestClient, article) -> None:
    reader = make_user()
    headers = auth(reader)

    for _ in range(2):
        response = client.delete(f"/api/v1/articles/{article['id']}/like", headers=headers)
        assert response.status_code == 200
        assert response.json()["likesCount"] == 0


def test_counter_counts_every_reader(client: TestClient, article) -> None:
    alice = make_user(name="Alice")
    bob = make_user(name="Bob")

    assert (
        client.post(f"/api/v1/articles/{article['id']}/like", headers=auth(alice)).json()[
            "likesCount"
        ]
        == 1
    )
    assert (
        client.post(f"/api/v1/articles/{article['id']}/like", headers=auth(bob)).json()[
            "likesCount"
        ]
        == 2
    )
    client.delete(f"/api/v1/articles/{article['id']}/like", headers=auth(alice))

    status = client.get(f"/api/v1/articles/{article['id']}/like-status", headers=auth(bob))
    assert status.json()["likesCount"] == 1
    assert status.json()["liked"] is True


def test_concurrent_likes_do_not_corrupt_the_counter(client: TestClient, article) -> None:
    readers = [make_user(name=f"Concurrent {index}") for index in range(5)]
    headers = [auth(reader) for reader in readers]

    def like(authorization: dict[str, str]) -> int:
        return client.post(
            f"/api/v1/articles/{article['id']}/like", headers=authorization
        ).status_code

    with ThreadPoolExecutor(max_workers=5) as pool:
        statuses = list(pool.map(like, headers))

    assert statuses == [200] * 5
    final = client.get(f"/api/v1/articles/{article['id']}/like-status").json()
    assert final["likesCount"] == 5

    # A stored count may only ever equal the number of like rows.
    from sqlalchemy import func, select

    from app.database.connection import engine
    from app.models.article import Article
    from app.models.like import ArticleLike
    from sqlalchemy.orm import Session

    import uuid

    article_id = uuid.UUID(article["id"])
    with Session(engine) as session:
        rows = session.scalar(
            select(func.count())
            .select_from(ArticleLike)
            .where(ArticleLike.article_id == article_id)
        )
        stored = session.get(Article, article_id).likes_count
    assert rows == stored == 5


def test_like_status_for_anonymous_and_authenticated(client: TestClient, article) -> None:
    reader = make_user()
    client.post(f"/api/v1/articles/{article['id']}/like", headers=auth(reader))

    anonymous = client.get(f"/api/v1/articles/{article['id']}/like-status")
    assert anonymous.status_code == 200
    assert anonymous.json()["liked"] is False
    assert anonymous.json()["likesCount"] == 1

    authenticated = client.get(
        f"/api/v1/articles/{article['id']}/like-status", headers=auth(reader)
    )
    assert authenticated.json()["liked"] is True


def test_like_status_hides_drafts_from_anonymous_readers(
    client: TestClient, catalog: None, author_user
) -> None:
    draft = create_article(client, author_user, title="Draft Like")

    assert client.get(f"/api/v1/articles/{draft['id']}/like-status").status_code == 404
    assert (
        client.post(
            f"/api/v1/articles/{draft['id']}/like", headers=auth(make_user())
        ).status_code
        == 404
    )


def test_my_likes_list(client: TestClient, article, author_user, editor) -> None:
    second = published_article(client, author_user, editor, title="Second Liked")
    reader = make_user()
    client.post(f"/api/v1/articles/{article['id']}/like", headers=auth(reader))
    client.post(f"/api/v1/articles/{second['id']}/like", headers=auth(reader))

    body = client.get("/api/v1/users/me/likes", headers=auth(reader)).json()

    assert body["total"] == 2
    assert body["items"][0]["id"] == second["id"]


def test_clients_cannot_set_the_like_counter(client: TestClient, article, author_user) -> None:
    response = client.patch(
        f"/api/v1/articles/{article['id']}",
        json={"likesCount": 9999},
        headers=auth(author_user),
    )

    assert response.status_code == 422
