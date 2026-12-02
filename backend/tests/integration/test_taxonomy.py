"""Category and tag endpoints, including safe deletion and link de-duplication."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from tests.content_helpers import (
    article_payload,
    auth,
    create_article,
    make_author,
    make_user,
    publish,
    seed_catalog,
)


@pytest.fixture()
def catalog() -> None:
    seed_catalog()


@pytest.fixture()
def editor():
    return make_user(role="editor")


# ---------------------------------------------------------------- categories --
def test_categories_are_public_and_count_published_articles(
    client: TestClient, catalog: None, editor
) -> None:
    writer = make_user(role="author", name="Ada Lovelace")
    make_author(writer, name="Ada Lovelace")
    draft = create_article(client, writer, title="Draft")
    published = create_article(client, writer, title="Live", category="python")
    publish(client, published["id"], editor)

    response = client.get("/api/v1/categories")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 4
    counts = {item["slug"]: item["articleCount"] for item in body["items"]}
    assert counts["artificial-intelligence"] == 0  # the draft does not count
    assert counts["python"] == 1
    ai = next(item for item in body["items"] if item["slug"] == "artificial-intelligence")
    assert ai["name"] == "Artificial Intelligence"
    assert ai["shortName"] == "AI"
    assert ai["tone"] == "blue"
    assert ai["featuredTags"] == []
    assert client.get("/api/v1/categories/nope").status_code == 404
    assert draft["status"] == "draft"


def test_editor_manages_categories(client: TestClient, catalog: None, editor) -> None:
    created = client.post(
        "/api/v1/categories",
        json={"name": "Data Engineering", "description": "Pipelines."},
        headers=auth(editor),
    )
    assert created.status_code == 201, created.text
    category = created.json()
    assert category["slug"] == "data-engineering"

    duplicate = client.post(
        "/api/v1/categories", json={"name": "data engineering"}, headers=auth(editor)
    )
    assert duplicate.status_code == 409

    updated = client.patch(
        f"/api/v1/categories/{category['id']}",
        json={"name": "Data Platforms", "slug": "data-platforms"},
        headers=auth(editor),
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Data Platforms"

    deleted = client.delete(f"/api/v1/categories/{category['id']}", headers=auth(editor))
    assert deleted.status_code == 200
    assert client.get("/api/v1/categories/data-platforms").status_code == 404


def test_reader_cannot_manage_categories(client: TestClient) -> None:
    reader = make_user(role="reader")

    assert (
        client.post("/api/v1/categories", json={"name": "Nope"}, headers=auth(reader)).status_code
        == 403
    )


def test_category_with_articles_cannot_be_deleted(
    client: TestClient, catalog: None, editor
) -> None:
    writer = make_user(role="author", name="Ada Lovelace")
    make_author(writer, name="Ada Lovelace")
    create_article(client, writer)

    category = client.get("/api/v1/categories/artificial-intelligence").json()
    response = client.delete(f"/api/v1/categories/{category['id']}", headers=auth(editor))

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CATEGORY_IN_USE"
    assert response.json()["error"]["details"]["articleCount"] == 1
    # The article is untouched.
    assert client.get("/api/v1/articles").json()["total"] == 0


# ---------------------------------------------------------------------- tags --
def test_tags_are_public_with_counts(client: TestClient, catalog: None, editor) -> None:
    writer = make_user(role="author", name="Ada Lovelace")
    make_author(writer, name="Ada Lovelace")
    article = create_article(client, writer)
    publish(client, article["id"], editor)

    body = client.get("/api/v1/tags").json()
    counts = {item["slug"]: item["articleCount"] for item in body["items"]}

    assert counts["inference"] == 1
    assert counts["testing"] == 0
    assert client.get("/api/v1/tags/inference").json()["name"] == "Inference"


def test_editor_manages_tags(client: TestClient, catalog: None, editor) -> None:
    created = client.post("/api/v1/tags", json={"name": "Vector Databases"}, headers=auth(editor))
    assert created.status_code == 201, created.text
    assert created.json()["slug"] == "vector-databases"

    duplicate = client.post("/api/v1/tags", json={"name": "vector databases"}, headers=auth(editor))
    assert duplicate.status_code == 409

    renamed = client.patch(
        f"/api/v1/tags/{created.json()['id']}",
        json={"name": "Vector Search"},
        headers=auth(editor),
    )
    assert renamed.status_code == 200
    assert renamed.json()["name"] == "Vector Search"

    assert client.patch(
        f"/api/v1/tags/{created.json()['id']}",
        json={"name": "Inference"},
        headers=auth(editor),
    ).status_code == 409


def test_reader_cannot_manage_tags(client: TestClient, catalog: None) -> None:
    reader = make_user(role="reader")
    tag = client.get("/api/v1/tags/inference").json()

    assert client.post("/api/v1/tags", json={"name": "Nope"}, headers=auth(reader)).status_code == 403
    assert client.patch(f"/api/v1/tags/{tag['id']}", json={"name": "X"}, headers=auth(reader)).status_code == 403
    assert client.delete(f"/api/v1/tags/{tag['id']}", headers=auth(reader)).status_code == 403


def test_article_tag_links_are_not_duplicated(
    client: TestClient, catalog: None
) -> None:
    writer = make_user(role="author", name="Ada Lovelace")
    make_author(writer, name="Ada Lovelace")

    article = client.post(
        "/api/v1/articles",
        json=article_payload(tags=["Inference", "inference", " Inference "]),
        headers=auth(writer),
    )
    assert article.status_code == 201, article.text
    assert article.json()["tags"] == ["Inference"]

    updated = client.patch(
        f"/api/v1/articles/{article.json()['id']}",
        json={"tags": ["Transformers", "transformers"]},
        headers=auth(writer),
    )
    assert updated.status_code == 200
    assert updated.json()["tags"] == ["Transformers"]

    again = client.patch(
        f"/api/v1/articles/{article.json()['id']}",
        json={"tags": ["Transformers"]},
        headers=auth(writer),
    )
    assert again.status_code == 200
    assert again.json()["tags"] == ["Transformers"]


def test_deleting_a_tag_detaches_it_without_touching_the_article(
    client: TestClient, catalog: None, editor
) -> None:
    writer = make_user(role="author", name="Ada Lovelace")
    make_author(writer, name="Ada Lovelace")
    article = create_article(client, writer)
    tag = client.get("/api/v1/tags/inference").json()

    response = client.delete(f"/api/v1/tags/{tag['id']}", headers=auth(editor))

    assert response.status_code == 200
    refreshed = client.get(f"/api/v1/articles/{article['slug']}", headers=auth(writer)).json()
    assert refreshed["tags"] == []
    assert refreshed["title"] == article["title"]
    assert client.get("/api/v1/tags/inference").status_code == 404
