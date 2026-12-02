"""Topic catalogue and persistent reader interest preferences."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.connection import engine
from app.models.topic import user_topics
from tests.content_helpers import auth, make_user, seed_topics


@pytest.fixture()
def topics() -> dict[str, str]:
    return {slug: str(topic_id) for slug, topic_id in seed_topics().items()}


def test_topics_are_public_and_do_not_leak_follow_state(
    client: TestClient, topics
) -> None:
    response = client.get("/api/v1/topics")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 12
    assert {item["slug"] for item in body["items"]} >= {
        "python",
        "system-design",
        "cybersecurity",
    }
    assert all(item["followedAt"] is None for item in body["items"])


def test_my_topics_requires_authentication(client: TestClient, topics) -> None:
    assert client.get("/api/v1/users/me/topics").status_code == 401
    assert client.put("/api/v1/users/me/topics", json={"topicSlugs": ["python"]}).status_code == 401


def test_replace_topics_with_slugs(client: TestClient, topics) -> None:
    reader = make_user(name="Interest Reader")

    response = client.put(
        "/api/v1/users/me/topics",
        json={"topicSlugs": ["python", "system-design", "cloud-computing"]},
        headers=auth(reader),
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 3
    assert {item["slug"] for item in body["items"]} == {
        "python",
        "system-design",
        "cloud-computing",
    }
    assert all(item["followedAt"] for item in body["items"])

    mine = client.get("/api/v1/users/me/topics", headers=auth(reader)).json()
    assert mine == body

    # The catalogue now reports the follow for this reader only.
    catalogue = client.get("/api/v1/topics", headers=auth(reader)).json()
    python = next(item for item in catalogue["items"] if item["slug"] == "python")
    assert python["followedAt"] is not None


def test_replace_is_a_replacement_not_a_merge(client: TestClient, topics) -> None:
    reader = make_user()
    headers = auth(reader)
    client.put(
        "/api/v1/users/me/topics",
        json={"topicSlugs": ["python", "devops"]},
        headers=headers,
    )

    replaced = client.put(
        "/api/v1/users/me/topics",
        json={"topicSlugs": ["emerging-tech"]},
        headers=headers,
    ).json()

    assert replaced["total"] == 1
    assert replaced["items"][0]["slug"] == "emerging-tech"


def test_replace_accepts_ids_and_slugs_together_and_deduplicates(
    client: TestClient, topics
) -> None:
    reader = make_user()

    response = client.put(
        "/api/v1/users/me/topics",
        json={
            "topicIds": [topics["python"], topics["python"]],
            "topicSlugs": ["python", "devops", "devops"],
        },
        headers=auth(reader),
    )

    assert response.status_code == 200
    assert response.json()["total"] == 2


def test_unknown_topics_are_rejected_without_changing_the_selection(
    client: TestClient, topics
) -> None:
    reader = make_user()
    headers = auth(reader)
    client.put(
        "/api/v1/users/me/topics", json={"topicSlugs": ["python"]}, headers=headers
    )

    bad_slug = client.put(
        "/api/v1/users/me/topics",
        json={"topicSlugs": ["python", "astrology"]},
        headers=headers,
    )
    bad_id = client.put(
        "/api/v1/users/me/topics",
        json={"topicIds": ["00000000-0000-0000-0000-000000000000"]},
        headers=headers,
    )

    assert bad_slug.status_code == 422
    assert bad_slug.json()["error"]["code"] == "UNKNOWN_TOPICS"
    assert bad_id.status_code == 422
    assert client.get("/api/v1/users/me/topics", headers=headers).json()["total"] == 1


def test_empty_replacement_clears_topics(client: TestClient, topics) -> None:
    reader = make_user()
    headers = auth(reader)
    client.put(
        "/api/v1/users/me/topics", json={"topicSlugs": ["python"]}, headers=headers
    )

    cleared = client.put(
        "/api/v1/users/me/topics", json={"topicSlugs": []}, headers=headers
    )

    assert cleared.status_code == 200
    assert cleared.json()["total"] == 0


def test_follow_and_unfollow_one_topic_are_idempotent(client: TestClient, topics) -> None:
    reader = make_user()
    headers = auth(reader)
    topic_id = topics["machine-learning"]

    first = client.post(f"/api/v1/users/me/topics/{topic_id}", headers=headers)
    second = client.post(f"/api/v1/users/me/topics/{topic_id}", headers=headers)
    assert first.status_code == 200
    assert first.json() == {
        "topicId": topic_id,
        "following": True,
        "followedTopicsCount": 1,
    }
    assert second.json()["followedTopicsCount"] == 1

    unfollowed = client.delete(f"/api/v1/users/me/topics/{topic_id}", headers=headers)
    again = client.delete(f"/api/v1/users/me/topics/{topic_id}", headers=headers)
    assert unfollowed.json()["following"] is False
    assert unfollowed.json()["followedTopicsCount"] == 0
    assert again.status_code == 200

    unknown = client.post(
        "/api/v1/users/me/topics/00000000-0000-0000-0000-000000000000", headers=headers
    )
    assert unknown.status_code == 404


def test_database_prevents_duplicate_topic_links(client: TestClient, topics) -> None:
    reader = make_user()
    topic_id = topics["python"]

    with Session(engine) as session:
        session.execute(
            insert(user_topics).values(
                user_id=reader.id, topic_id=uuid.UUID(topic_id)
            )
        )
        session.commit()
        with pytest.raises(IntegrityError):
            session.execute(
                insert(user_topics).values(
                    user_id=reader.id, topic_id=uuid.UUID(topic_id)
                )
            )
            session.commit()
        session.rollback()
