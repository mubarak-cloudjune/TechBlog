"""Author following: idempotency, derived follower counts, list and isolation."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.connection import engine
from app.models.author_follower import author_followers
from tests.content_helpers import auth, make_author, make_user


@pytest.fixture()
def authors() -> list:
    return [make_author(name=name) for name in ("Ada Lovelace", "Grace Hopper")]


def test_following_requires_authentication(client: TestClient, authors) -> None:
    assert client.post(f"/api/v1/authors/{authors[0].id}/follow").status_code == 401
    assert client.get("/api/v1/users/me/followed-authors").status_code == 401


def test_follow_unfollow_and_recomputed_count(client: TestClient, authors) -> None:
    reader = make_user()
    headers = auth(reader)
    author = authors[0]

    followed = client.post(f"/api/v1/authors/{author.id}/follow", headers=headers)
    assert followed.status_code == 200, followed.text
    assert followed.json() == {
        "authorId": str(author.id),
        "following": True,
        "followersCount": 1,
    }

    # The public profile reports a count derived from the records.
    profile = client.get(f"/api/v1/authors/{author.slug}").json()
    assert profile["followersCount"] == 1

    unfollowed = client.delete(f"/api/v1/authors/{author.id}/follow", headers=headers)
    assert unfollowed.status_code == 200
    assert unfollowed.json()["following"] is False
    assert unfollowed.json()["followersCount"] == 0
    assert client.get(f"/api/v1/authors/{author.slug}").json()["followersCount"] == 0


def test_duplicate_follow_and_unfollow_are_idempotent(
    client: TestClient, authors
) -> None:
    reader = make_user()
    headers = auth(reader)
    author = authors[0]

    for _ in range(3):
        assert (
            client.post(f"/api/v1/authors/{author.id}/follow", headers=headers).json()[
                "followersCount"
            ]
            == 1
        )
    for _ in range(2):
        assert (
            client.delete(f"/api/v1/authors/{author.id}/follow", headers=headers).json()[
                "followersCount"
            ]
            == 0
        )


def test_two_readers_increment_the_same_author(client: TestClient, authors) -> None:
    alice = make_user(name="Alice")
    bob = make_user(name="Bob")
    author = authors[0]

    client.post(f"/api/v1/authors/{author.id}/follow", headers=auth(alice))
    second = client.post(f"/api/v1/authors/{author.id}/follow", headers=auth(bob))

    assert second.json()["followersCount"] == 2
    listing = client.get("/api/v1/authors", params={"search": author.name}).json()
    assert listing["items"][0]["followersCount"] == 2


def test_follow_status_anonymous_and_authenticated(client: TestClient, authors) -> None:
    reader = make_user()
    author = authors[0]
    client.post(f"/api/v1/authors/{author.id}/follow", headers=auth(reader))

    anonymous = client.get(f"/api/v1/authors/{author.id}/follow-status").json()
    assert anonymous == {
        "authorId": str(author.id),
        "following": False,
        "followersCount": 1,
    }

    authenticated = client.get(
        f"/api/v1/authors/{author.id}/follow-status", headers=auth(reader)
    ).json()
    assert authenticated["following"] is True


def test_followed_authors_list_has_the_public_profile_fields(
    client: TestClient, authors
) -> None:
    reader = make_user()
    author = authors[0]
    client.post(f"/api/v1/authors/{author.id}/follow", headers=auth(reader))

    body = client.get("/api/v1/users/me/followed-authors", headers=auth(reader)).json()

    assert body["total"] == 1
    item = body["items"][0]
    assert {
        "id",
        "slug",
        "name",
        "initials",
        "role",
        "affiliation",
        "bio",
        "articlesCount",
        "followersCount",
    } <= set(item)
    assert item["id"] == str(author.id)
    assert item["followersCount"] == 1


def test_following_is_isolated_between_users(client: TestClient, authors) -> None:
    alice = make_user(name="Alice")
    bob = make_user(name="Bob")
    author = authors[0]
    client.post(f"/api/v1/authors/{author.id}/follow", headers=auth(alice))

    assert (
        client.get("/api/v1/users/me/followed-authors", headers=auth(bob)).json()["total"]
        == 0
    )

    # Bob unfollowing must not remove Alice's relationship.
    client.delete(f"/api/v1/authors/{author.id}/follow", headers=auth(bob))
    assert client.get(f"/api/v1/authors/{author.id}/follow-status", headers=auth(alice)).json()[
        "following"
    ] is True


def test_following_an_unknown_author_is_404(client: TestClient) -> None:
    reader = make_user()
    unknown = "00000000-0000-0000-0000-000000000000"

    assert (
        client.post(f"/api/v1/authors/{unknown}/follow", headers=auth(reader)).status_code
        == 404
    )
    assert (
        client.delete(f"/api/v1/authors/{unknown}/follow", headers=auth(reader)).status_code
        == 404
    )
    assert client.get(f"/api/v1/authors/{unknown}/follow-status").status_code == 404


def test_database_prevents_duplicate_follows(client: TestClient, authors) -> None:
    reader = make_user()
    author = authors[0]

    with Session(engine) as session:
        session.execute(
            insert(author_followers).values(user_id=reader.id, author_id=author.id)
        )
        session.commit()
        with pytest.raises(IntegrityError):
            session.execute(
                insert(author_followers).values(user_id=reader.id, author_id=author.id)
            )
            session.commit()
        session.rollback()
