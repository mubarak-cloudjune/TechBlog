"""Integration tests for self-service authoring, ownership, and AI status."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.database.connection import SessionLocal
from app.models.category import Category
from app.models.tag import Tag
from tests.conftest import bootstrap_csrf, csrf_headers, signup


def _article_payload(title: str = "My First Engineering Post") -> dict:
    return {
        "title": title,
        "subtitle": "A practical walkthrough",
        "excerpt": "Testing end-to-end authoring.",
        "category": "artificial-intelligence",
        "tags": ["Python"],
        "sections": [
            {
                "id": "intro",
                "heading": "Introduction",
                "paragraphs": ["First paragraph of content."],
            }
        ],
        "status": "draft",
    }


def test_authenticated_user_can_write_edit_publish_and_delete_own_article(
    client: TestClient
) -> None:
    with SessionLocal() as db:
        db.add(Category(slug="artificial-intelligence", name="Artificial Intelligence"))
        db.add(Tag(slug="python", name="Python"))
        db.commit()
    bootstrap_csrf(client)
    signup(client, name="Alice Dev", email="alice@techblog.dev", password="correct-horse-battery-9")

    # Activate author profile for the newly signed-up reader.
    author_res = client.post("/api/v1/authors/me", headers=csrf_headers(client))
    assert author_res.status_code == 200
    assert author_res.json()["name"] == "Alice Dev"

    # Create draft article.
    create_res = client.post(
        "/api/v1/articles",
        json=_article_payload(),
        headers=csrf_headers(client),
    )
    assert create_res.status_code == 201
    article = create_res.json()
    assert article["status"] == "draft"

    # Appears in /articles/mine.
    mine_res = client.get("/api/v1/articles/mine")
    assert mine_res.status_code == 200
    assert mine_res.json()["total"] == 1

    # Edit own article.
    patch_res = client.patch(
        f"/api/v1/articles/{article['id']}",
        json={"title": "Updated Engineering Post"},
        headers=csrf_headers(client),
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["title"] == "Updated Engineering Post"

    # Publish own article.
    pub_res = client.post(
        f"/api/v1/articles/{article['id']}/publish",
        headers=csrf_headers(client),
    )
    assert pub_res.status_code == 200
    assert pub_res.json()["status"] == "published"

    # Delete/archive own published article -> archives it.
    del_res = client.delete(
        f"/api/v1/articles/{article['id']}",
        headers=csrf_headers(client),
    )
    assert del_res.status_code == 200
    assert del_res.json()["archived"] is True


def test_ai_status_endpoint_never_exposes_secret(client: TestClient) -> None:
    res = client.get("/api/v1/ai/status")
    assert res.status_code == 200
    body = res.json()
    assert "configured" in body
    assert "apiKey" not in body
    assert "geminiApiKey" not in body
