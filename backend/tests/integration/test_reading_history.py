"""Reading history: progress upsert, validation, completion, listing and clearing."""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.connection import engine
from app.models.reading_history import ReadingHistory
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


def _save(client: TestClient, article_id: str, user, **body):
    return client.put(
        f"/api/v1/users/me/reading-history/{article_id}", json=body, headers=auth(user)
    )


def test_reading_history_requires_authentication(client: TestClient, article) -> None:
    response = client.put(
        f"/api/v1/users/me/reading-history/{article['id']}", json={"progressPercent": 10}
    )
    assert response.status_code == 401
    assert client.get("/api/v1/users/me/reading-history").status_code == 401


def test_progress_creates_a_single_row_and_updates_it(
    client: TestClient, article
) -> None:
    reader = make_user()

    created = _save(client, article["id"], reader, progressPercent=20)
    assert created.status_code == 200, created.text
    body = created.json()
    assert body["articleId"] == article["id"]
    assert body["progressPercent"] == 20
    assert body["completed"] is False
    assert body["lastReadAt"]
    assert body["article"]["slug"] == article["slug"]

    updated = _save(client, article["id"], reader, progressPercent=65)
    assert updated.status_code == 200
    assert updated.json()["progressPercent"] == 65
    assert updated.json()["lastReadAt"] >= body["lastReadAt"]

    history = client.get("/api/v1/users/me/reading-history", headers=auth(reader)).json()
    assert history["total"] == 1
    assert history["items"][0]["progressPercent"] == 65


@pytest.mark.parametrize("progress", [-1, 101, 250, "abc", None])
def test_invalid_progress_is_rejected(client: TestClient, article, progress) -> None:
    reader = make_user()
    response = _save(client, article["id"], reader, progressPercent=progress)

    assert response.status_code == 422
    assert client.get("/api/v1/users/me/reading-history", headers=auth(reader)).json()[
        "total"
    ] == 0


def test_database_rejects_out_of_range_progress(client: TestClient, article) -> None:
    reader = make_user()
    with Session(engine) as session, pytest.raises(IntegrityError):
        session.add(
            ReadingHistory(
                user_id=reader.id,
                article_id=uuid.UUID(article["id"]),
                progress_percent=150,
            )
        )
        session.commit()

    # The rolled-back row must not be present.
    assert client.get("/api/v1/users/me/reading-history", headers=auth(reader)).json()[
        "total"
    ] == 0


def test_hundred_percent_marks_completed_and_completion_sticks(
    client: TestClient, article
) -> None:
    reader = make_user()

    finished = _save(client, article["id"], reader, progressPercent=100)
    assert finished.status_code == 200
    assert finished.json()["completed"] is True

    # Scrolling back up neither lowers the stored progress nor erases that the
    # article was finished.
    revisited = _save(client, article["id"], reader, progressPercent=40)
    assert revisited.json()["completed"] is True
    assert revisited.json()["progressPercent"] == 100


def test_progress_never_regresses(client: TestClient, article) -> None:
    reader = make_user()

    _save(client, article["id"], reader, progressPercent=65)
    lowered = _save(client, article["id"], reader, progressPercent=20)

    assert lowered.status_code == 200
    assert lowered.json()["progressPercent"] == 65
    history = client.get("/api/v1/users/me/reading-history", headers=auth(reader)).json()
    assert history["items"][0]["progressPercent"] == 65


def test_explicit_completed_flag_is_honoured(client: TestClient, article) -> None:
    reader = make_user()

    response = _save(client, article["id"], reader, progressPercent=88, completed=True)

    assert response.status_code == 200
    assert response.json()["completed"] is True


def test_history_list_includes_the_article_and_sorts_recent_first(
    client: TestClient, catalog: None, author_user, editor
) -> None:
    first = published_article(client, author_user, editor, title="Read First")
    second = published_article(client, author_user, editor, title="Read Second")
    reader = make_user()

    _save(client, first["id"], reader, progressPercent=30)
    _save(client, second["id"], reader, progressPercent=70)

    body = client.get(
        "/api/v1/users/me/reading-history", params={"pageSize": 10}, headers=auth(reader)
    ).json()

    assert body["total"] == 2
    assert body["items"][0]["article"]["id"] == second["id"]
    entry = body["items"][0]
    assert {
        "articleId",
        "progressPercent",
        "completed",
        "lastReadAt",
        "article",
    } <= set(entry)
    assert entry["article"]["author"]["name"] == "Ada Lovelace"
    assert entry["article"]["categoryLabel"] == "Artificial Intelligence"
    assert entry["article"]["coverIllustration"]


def test_clear_history_removes_only_the_callers_rows(
    client: TestClient, article
) -> None:
    alice = make_user(name="Alice")
    bob = make_user(name="Bob")
    _save(client, article["id"], alice, progressPercent=50)
    _save(client, article["id"], bob, progressPercent=80)

    response = client.delete("/api/v1/users/me/reading-history", headers=auth(alice))

    assert response.status_code == 200
    assert response.json() == {"message": "Reading history cleared", "deleted": 1}
    assert client.get("/api/v1/users/me/reading-history", headers=auth(alice)).json()[
        "total"
    ] == 0
    assert client.get("/api/v1/users/me/reading-history", headers=auth(bob)).json()[
        "total"
    ] == 1
    # The articles themselves survive a cleared history.
    assert client.get(f"/api/v1/articles/{article['slug']}").status_code == 200


def test_history_is_isolated_between_users(client: TestClient, article) -> None:
    alice = make_user(name="Alice")
    bob = make_user(name="Bob")
    _save(client, article["id"], alice, progressPercent=10)

    assert client.get("/api/v1/users/me/reading-history", headers=auth(bob)).json()[
        "total"
    ] == 0


def test_progress_on_an_invisible_article_is_404(
    client: TestClient, catalog: None, author_user
) -> None:
    draft = create_article(client, author_user, title="Hidden Draft")
    reader = make_user()

    assert _save(client, draft["id"], reader, progressPercent=10).status_code == 404
    assert (
        _save(client, "00000000-0000-0000-0000-000000000000", reader, progressPercent=10).status_code
        == 404
    )
