"""Authorization and CSRF behaviour for the Phase 3 endpoints."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.database.connection import engine
from app.models.user import User
from tests.conftest import USER, bootstrap_csrf, csrf_headers, signin, signup
from tests.content_helpers import (
    article_payload,
    auth,
    create_article,
    make_author,
    make_user,
    publish,
    seed_catalog,
)


def _set_role(email: str, role: str) -> None:
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE users SET role = :role WHERE email = :email"),
            {"role": role, "email": email},
        )


@pytest.fixture()
def catalog() -> None:
    seed_catalog()


def test_anonymous_cannot_create_articles(client: TestClient, catalog: None) -> None:
    response = client.post("/api/v1/articles", json=article_payload())

    assert response.status_code == 401


def test_reader_cannot_create_articles(client: TestClient, catalog: None) -> None:
    reader = make_user(role="reader")

    response = client.post("/api/v1/articles", json=article_payload(), headers=auth(reader))

    assert response.status_code == 403
    assert "author" in response.json()["error"]["details"]["requiredRoles"]


def test_author_without_a_profile_is_told_what_is_missing(
    client: TestClient, catalog: None
) -> None:
    writer = make_user(role="author")

    response = client.post("/api/v1/articles", json=article_payload(), headers=auth(writer))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "AUTHOR_PROFILE_REQUIRED"


def test_authors_can_only_edit_their_own_articles(client: TestClient, catalog: None) -> None:
    owner = make_user(role="author", name="Ada Lovelace")
    make_author(owner, name="Ada Lovelace")
    intruder = make_user(role="author", name="Charles Babbage")
    make_author(intruder, name="Charles Babbage")

    article = create_article(client, owner)

    own_edit = client.patch(
        f"/api/v1/articles/{article['id']}",
        json={"title": "Own edit"},
        headers=auth(owner),
    )
    assert own_edit.status_code == 200

    foreign_edit = client.patch(
        f"/api/v1/articles/{article['id']}",
        json={"title": "Hijacked"},
        headers=auth(intruder),
    )
    assert foreign_edit.status_code == 403
    assert foreign_edit.json()["error"]["code"] == "NOT_ARTICLE_OWNER"

    foreign_delete = client.delete(
        f"/api/v1/articles/{article['id']}", headers=auth(intruder)
    )
    assert foreign_delete.status_code == 403


def test_editors_can_edit_any_article(
    client: TestClient, catalog: None, editor=None
) -> None:
    owner = make_user(role="author", name="Ada Lovelace")
    make_author(owner, name="Ada Lovelace")
    editor = make_user(role="editor")
    article = create_article(client, owner)

    response = client.patch(
        f"/api/v1/articles/{article['id']}",
        json={"subtitle": "Reviewed by the desk"},
        headers=auth(editor),
    )

    assert response.status_code == 200
    assert response.json()["subtitle"] == "Reviewed by the desk"


def test_admins_can_publish(client: TestClient, catalog: None) -> None:
    writer = make_user(role="author", name="Ada Lovelace")
    make_author(writer, name="Ada Lovelace")
    admin = make_user(role="admin")
    article = create_article(client, writer)

    published = client.post(f"/api/v1/articles/{article['id']}/publish", headers=auth(admin))

    assert published.status_code == 200
    assert published.json()["status"] == "published"


def test_unpublished_work_visibility(client: TestClient, catalog: None) -> None:
    writer = make_user(role="author", name="Ada Lovelace")
    make_author(writer, name="Ada Lovelace")
    editor = make_user(role="editor")
    article = create_article(client, writer, title="Confidential Draft")
    client.post(f"/api/v1/articles/{article['id']}/submit-review", headers=auth(writer))

    assert client.get(f"/api/v1/articles/{article['slug']}").status_code == 404
    reader = make_user(role="reader")
    assert client.get(f"/api/v1/articles/{article['slug']}", headers=auth(reader)).status_code == 404
    assert client.get(f"/api/v1/articles/{article['slug']}", headers=auth(editor)).status_code == 200
    assert client.get(f"/api/v1/articles/{article['slug']}", headers=auth(writer)).status_code == 200


def test_invalid_token_is_rejected_not_downgraded(client: TestClient) -> None:
    response = client.get(
        "/api/v1/articles/anything", headers={"Authorization": "Bearer not-a-token"}
    )

    assert response.status_code == 401


def test_cookie_session_and_csrf_still_work_for_article_creation(
    client: TestClient, catalog: None
) -> None:
    """The Phase 2 cookie flow authenticates the new endpoints, and CSRF is enforced."""
    response = signup(client)
    assert response.status_code == 201, response.text
    _set_role(USER["email"], "author")

    signin(client)  # refresh the session after the role change
    headers = csrf_headers(client)

    profile = client.post("/api/v1/authors", json={"name": USER["name"]}, headers=headers)
    assert profile.status_code == 201, profile.text

    created = client.post("/api/v1/articles", json=article_payload(), headers=headers)
    assert created.status_code == 201, created.text
    assert created.json()["author"]["slug"] == profile.json()["slug"]

    # Same request without the CSRF header is refused by the middleware.
    missing = client.post("/api/v1/articles", json=article_payload(subtitle="No CSRF"))
    assert missing.status_code == 403
    assert "CSRF" in missing.json()["error"]["code"]


def test_bearer_requests_are_exempt_from_csrf(client: TestClient, catalog: None) -> None:
    writer = make_user(role="author", name="Ada Lovelace")
    make_author(writer, name="Ada Lovelace")

    response = client.post("/api/v1/articles", json=article_payload(), headers=auth(writer))

    assert response.status_code == 201


def test_tokens_are_revalidated_against_the_database(
    client: TestClient, catalog: None
) -> None:
    """A token for a deleted account must not keep working."""
    writer = make_user(role="author")
    token = create_access_token(subject=writer.id)
    with Session(engine) as session:
        account = session.get(User, writer.id)
        assert account is not None
        session.delete(account)
        session.commit()

    response = client.post(
        "/api/v1/articles",
        json=article_payload(),
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 401


def test_editor_only_endpoints_reject_authors(client: TestClient, catalog: None) -> None:
    writer = make_user(role="author", name="Ada Lovelace")
    make_author(writer, name="Ada Lovelace")
    other_writer = make_user(role="author", name="Grace Hopper")
    make_author(other_writer, name="Grace Hopper")
    article = create_article(client, writer)

    # An author cannot publish someone else's article, and cannot archive.
    assert (
        client.post(f"/api/v1/articles/{article['id']}/publish", headers=auth(other_writer)).status_code
        == 403
    )
    assert (
        client.post(f"/api/v1/articles/{article['id']}/archive", headers=auth(writer)).status_code
        == 403
    )
    # An author can publish their own article.
    assert (
        client.post(f"/api/v1/articles/{article['id']}/publish", headers=auth(writer)).status_code
        == 200
    )
