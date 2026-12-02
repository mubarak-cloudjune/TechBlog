"""Dashboard: live counts, embedded lists, consistency after changes, isolation."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tests.content_helpers import (
    auth,
    make_author,
    make_user,
    published_article,
    seed_catalog,
    seed_topics,
)


@pytest.fixture()
def catalogue() -> dict[str, str]:
    seed_catalog()
    return {slug: str(topic_id) for slug, topic_id in seed_topics().items()}


@pytest.fixture()
def author_user():
    user = make_user(role="author", name="Ada Lovelace")
    make_author(user, name="Ada Lovelace")
    return user


@pytest.fixture()
def editor():
    return make_user(role="editor", name="Editorial Desk")


@pytest.fixture()
def articles(client: TestClient, catalogue, author_user, editor) -> list[dict]:
    return [
        published_article(client, author_user, editor, title=f"Dashboard Essay {index}")
        for index in range(1, 4)
    ]


def test_dashboard_requires_authentication(client: TestClient) -> None:
    assert client.get("/api/v1/users/me/dashboard").status_code == 401


def test_empty_dashboard_reports_zeroes_and_the_caller(
    client: TestClient, catalogue
) -> None:
    reader = make_user(name="Empty Reader")
    body = client.get("/api/v1/users/me/dashboard", headers=auth(reader)).json()

    assert body["user"]["id"] == str(reader.id)
    assert body["user"]["name"] == "Empty Reader"
    assert body["user"]["email"] == reader.email
    assert body["stats"] == {
        "bookmarksCount": 0,
        "likedArticlesCount": 0,
        "articlesReadCount": 0,
        "completedArticlesCount": 0,
        "followedAuthorsCount": 0,
        "followedTopicsCount": 0,
    }
    assert body["recentlyRead"] == []
    assert body["recentBookmarks"] == []
    assert body["followedAuthors"] == []
    assert body["followedTopics"] == []


def test_dashboard_counts_reflect_actual_records(
    client: TestClient, articles, catalogue, author_user
) -> None:
    reader = make_user(name="Active Reader")
    headers = auth(reader)

    for article in articles[:2]:
        client.post(f"/api/v1/articles/{article['id']}/bookmark", headers=headers)
    client.post(f"/api/v1/articles/{articles[0]['id']}/like", headers=headers)
    client.put(
        f"/api/v1/users/me/reading-history/{articles[0]['id']}",
        json={"progressPercent": 100},
        headers=headers,
    )
    client.put(
        f"/api/v1/users/me/reading-history/{articles[1]['id']}",
        json={"progressPercent": 45},
        headers=headers,
    )

    profile = client.get("/api/v1/authors", params={"search": "Ada"}).json()["items"][0]
    client.post(f"/api/v1/authors/{profile['id']}/follow", headers=headers)
    client.put(
        "/api/v1/users/me/topics",
        json={"topicSlugs": ["python", "devops"]},
        headers=headers,
    )

    body = client.get("/api/v1/users/me/dashboard", headers=headers).json()

    assert body["stats"] == {
        "bookmarksCount": 2,
        "likedArticlesCount": 1,
        "articlesReadCount": 2,
        "completedArticlesCount": 1,
        "followedAuthorsCount": 1,
        "followedTopicsCount": 2,
    }
    assert len(body["recentlyRead"]) == 2
    assert body["recentlyRead"][0]["article"]["title"] == "Dashboard Essay 2"
    assert len(body["recentBookmarks"]) == 2
    assert {item["title"] for item in body["recentBookmarks"]} == {
        "Dashboard Essay 1",
        "Dashboard Essay 2",
    }
    assert body["followedAuthors"][0]["name"] == "Ada Lovelace"
    assert {item["slug"] for item in body["followedTopics"]} == {"python", "devops"}


def test_dashboard_counts_follow_removals(client: TestClient, articles, catalogue) -> None:
    reader = make_user()
    headers = auth(reader)
    article = articles[0]
    client.post(f"/api/v1/articles/{article['id']}/bookmark", headers=headers)
    client.post(f"/api/v1/articles/{article['id']}/like", headers=headers)
    client.put(
        f"/api/v1/users/me/reading-history/{article['id']}",
        json={"progressPercent": 30},
        headers=headers,
    )

    client.delete(f"/api/v1/articles/{article['id']}/bookmark", headers=headers)
    client.delete(f"/api/v1/articles/{article['id']}/like", headers=headers)
    client.delete("/api/v1/users/me/reading-history", headers=headers)

    stats = client.get("/api/v1/users/me/dashboard", headers=headers).json()["stats"]
    assert stats["bookmarksCount"] == 0
    assert stats["likedArticlesCount"] == 0
    assert stats["articlesReadCount"] == 0
    assert stats["completedArticlesCount"] == 0


def test_embedded_lists_are_limited(client: TestClient, catalogue, author_user, editor) -> None:
    created = [
        published_article(client, author_user, editor, title=f"Bulk Essay {index}")
        for index in range(6)
    ]
    reader = make_user()
    headers = auth(reader)
    for article in created:
        client.post(f"/api/v1/articles/{article['id']}/bookmark", headers=headers)
        client.put(
            f"/api/v1/users/me/reading-history/{article['id']}",
            json={"progressPercent": 10},
            headers=headers,
        )

    body = client.get("/api/v1/users/me/dashboard", headers=headers).json()

    assert body["stats"]["bookmarksCount"] == 6
    assert body["stats"]["articlesReadCount"] == 6
    assert len(body["recentBookmarks"]) == 4
    assert len(body["recentlyRead"]) == 4


def test_dashboard_is_isolated_between_users(client: TestClient, articles) -> None:
    alice = make_user(name="Alice")
    bob = make_user(name="Bob")
    client.post(f"/api/v1/articles/{articles[0]['id']}/bookmark", headers=auth(alice))

    bob_body = client.get("/api/v1/users/me/dashboard", headers=auth(bob)).json()
    alice_body = client.get("/api/v1/users/me/dashboard", headers=auth(alice)).json()

    assert bob_body["user"]["name"] == "Bob"
    assert bob_body["stats"]["bookmarksCount"] == 0
    assert alice_body["stats"]["bookmarksCount"] == 1
