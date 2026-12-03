"""Studio, recommendation and AI integration coverage.

Every AI call is served by a deterministic fake. No test talks to a provider and no
test needs a real API key.
"""

from __future__ import annotations

import json
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.dependencies import get_ai_metadata_service, get_article_ai_service
from app.core.config import Settings
from app.database.connection import SessionLocal, engine
from app.main import app
from app.models.user import User
from app.repositories.follow_repository import FollowRepository
from app.repositories.topic_repository import TopicRepository
from app.schemas.ai import ArticleAiResponse
from app.services.ai_metadata_service import AiMetadataService
from app.services.admin_bootstrap_service import bootstrap_admin
from tests.content_helpers import (
    article_payload,
    auth,
    create_article,
    make_author,
    make_user,
    publish,
    seed_catalog,
    seed_topics,
)


class FakeGroq:
    def __init__(self, raw: str) -> None:
        self.raw = raw
        self.calls = 0

    def generate_json(self, *, system_instruction: str, prompt: str) -> str:
        self.calls += 1
        return self.raw


@pytest.fixture()
def catalog() -> None:
    seed_catalog()
    seed_topics()


@pytest.fixture()
def fake_ai():
    """Override the AI dependency with a fake provider for the whole test."""
    created: list[Session] = []

    def install(raw: str) -> FakeGroq:
        db = SessionLocal()
        created.append(db)
        fake = FakeGroq(raw)
        service = AiMetadataService(db, client=fake)
        app.dependency_overrides[get_ai_metadata_service] = lambda: service
        return fake

    yield install
    app.dependency_overrides.pop(get_ai_metadata_service, None)
    for db in created:
        db.close()


# ------------------------------------------------------------------ studio ---
def test_studio_profile_explains_whether_the_account_can_write(
    client: TestClient, catalog: None
) -> None:
    writer = make_user(role="author", name="Ada Lovelace")
    make_author(writer, name="Ada Lovelace")

    response = client.get("/api/v1/studio/me", headers=auth(writer))

    assert response.status_code == 200
    body = response.json()
    assert body["canWrite"] is True
    assert body["hasAuthorProfile"] is True
    assert body["authorName"] == "Ada Lovelace"


def test_studio_lists_only_my_articles_and_hides_foreign_drafts(
    client: TestClient, catalog: None
) -> None:
    owner = make_user(role="author", name="Ada Lovelace")
    make_author(owner, name="Ada Lovelace")
    intruder = make_user(role="author", name="Charles Babbage")
    make_author(intruder, name="Charles Babbage")

    mine = create_article(client, owner, title="My draft")
    foreign = create_article(client, intruder, title="Their draft")

    listing = client.get("/api/v1/studio/articles", headers=auth(owner))
    assert listing.status_code == 200
    body = listing.json()
    assert [item["id"] for item in body["items"]] == [mine["id"]]
    assert body["total"] == 1

    own_detail = client.get(f"/api/v1/studio/articles/{mine['id']}", headers=auth(owner))
    assert own_detail.status_code == 200
    assert own_detail.json()["status"] == "draft"

    foreign_detail = client.get(
        f"/api/v1/studio/articles/{foreign['id']}", headers=auth(owner)
    )
    assert foreign_detail.status_code == 404


def test_editor_sees_the_whole_studio_workspace(
    client: TestClient, catalog: None
) -> None:
    writer = make_user(role="author", name="Ada Lovelace")
    make_author(writer, name="Ada Lovelace")
    create_article(client, writer, title="Draft one")
    create_article(client, writer, title="Draft two")
    editor = make_user(role="editor", name="Editorial Desk")

    response = client.get("/api/v1/studio/articles", headers=auth(editor))

    assert response.status_code == 200
    assert response.json()["total"] == 2


# --------------------------------------------------------- recommendations ---
def test_recommendations_use_followed_authors_and_topics(
    client: TestClient, catalog: None
) -> None:
    reader = make_user(role="reader", name="Reader One")
    followed = make_user(role="author", name="Followed Author")
    followed_author = make_author(followed, name="Followed Author")
    other = make_user(role="author", name="Other Author")
    make_author(other, name="Other Author")
    editor = make_user(role="editor", name="Editor")

    with Session(engine) as db:
        FollowRepository(db).follow(reader.id, followed_author.id)
        artificial = TopicRepository(db).get_by_slug("artificial-intelligence")
        assert artificial is not None
        TopicRepository(db).follow(reader.id, artificial.id)
        db.commit()

    matching = publish(
        client,
        create_article(client, followed, title="Matching systems piece")["id"],
        editor,
    )
    create_article(client, other, title="Unrelated draft")

    response = client.get(
        "/api/v1/users/me/recommendations", headers=auth(reader)
    )

    assert response.status_code == 200
    body = response.json()
    assert body["personalized"] is True
    assert body["signals"]["followedAuthors"] == 1
    assert body["signals"]["followedTopics"] == 1
    assert [item["article"]["id"] for item in body["items"]] == [matching["id"]]
    assert "followed_author" in body["items"][0]["reasonCodes"]
    assert body["items"][0]["reasons"]


def test_guest_recommendations_fall_back_to_published_work(
    client: TestClient, catalog: None
) -> None:
    author = make_user(role="author", name="Ada Lovelace")
    make_author(author, name="Ada Lovelace")
    editor = make_user(role="editor", name="Editor")

    live = publish(client, create_article(client, author)["id"], editor)
    create_article(client, author, title="Still a draft")

    response = client.get("/api/v1/users/me/recommendations")

    assert response.status_code == 200
    body = response.json()
    assert body["personalized"] is False
    assert body["signals"]["personalized"] is False
    assert [item["article"]["id"] for item in body["items"]] == [live["id"]]
    assert body["items"][0]["reasons"]
    assert body["items"][0]["score"] >= 0


def test_recommendations_return_an_empty_page_when_nothing_is_published(
    client: TestClient, catalog: None
) -> None:
    response = client.get("/api/v1/users/me/recommendations")

    assert response.status_code == 200
    body = response.json()
    assert body["items"] == []
    assert body["total"] == 0
    assert body["totalPages"] == 0
    assert body["personalized"] is False


# ---------------------------------------------------------- admin console ---
def test_admin_overview_requires_an_editorial_role(
    client: TestClient, catalog: None
) -> None:
    reader = make_user(role="reader")

    response = client.get("/api/v1/admin/overview", headers=auth(reader))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "PERMISSION_DENIED"


def test_admin_overview_reports_counts_and_the_review_queue(
    client: TestClient, catalog: None
) -> None:
    editor = make_user(role="editor", name="Editorial Desk")
    author = make_user(role="author", name="Ada Lovelace")
    make_author(author, name="Ada Lovelace")
    pending = create_article(client, author, title="Waiting for review")
    submitted = client.post(
        f"/api/v1/articles/{pending['id']}/submit-review", headers=auth(author)
    )
    assert submitted.status_code == 200, submitted.text

    response = client.get("/api/v1/admin/overview", headers=auth(editor))

    assert response.status_code == 200
    body = response.json()
    assert body["usersTotal"] == 2
    assert body["usersByRole"]["editor"] == 1
    assert body["usersByRole"]["author"] == 1
    assert body["articlesTotal"] == 1
    assert body["articlesByStatus"]["in_review"] == 1
    assert body["articlesByStatus"]["published"] == 0
    assert body["categoriesTotal"] >= 4
    assert body["tagsTotal"] >= 3
    assert [item["id"] for item in body["reviewQueue"]] == [pending["id"]]
    assert body["recentUsers"]
    assert "hashedPassword" not in body["recentUsers"][0]


def test_admin_user_directory_filters_by_role_and_hides_credentials(
    client: TestClient, catalog: None
) -> None:
    editor = make_user(role="editor", name="Editorial Desk")
    make_user(role="author", name="Ada Lovelace")
    make_user(role="reader", name="Reader One")

    response = client.get(
        "/api/v1/admin/users",
        params={"role": "author", "pageSize": 10},
        headers=auth(editor),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["role"] == "author"
    assert body["items"][0]["name"] == "Ada Lovelace"
    assert "hashedPassword" not in body["items"][0]
    assert "password" not in body["items"][0]


def test_admin_user_directory_requires_an_editorial_role(
    client: TestClient, catalog: None
) -> None:
    author = make_user(role="author", name="Ada Lovelace")

    response = client.get("/api/v1/admin/users", headers=auth(author))

    assert response.status_code == 403


# ------------------------------------------------------------- AI metadata ---
VALID_METADATA = {
    "title": "Deterministic Retrieval Pipelines",
    "subtitle": "A practical systems view",
    "excerpt": "How to build retrieval that stays reproducible.",
    "seoDescription": "A concise guide to deterministic retrieval pipelines for technical teams.",
    "tags": ["Inference", "not-a-real-tag"],
    "category": "artificial-intelligence",
    "readingLevel": "advanced",
    "readingTimeMinutes": 7,
}


def _ai_payload() -> dict:
    return {
        "title": "Working title",
        "content": "A" * 80,
        "category": "artificial-intelligence",
        "tags": ["Inference"],
    }


def test_ai_metadata_requires_a_writing_role(
    client: TestClient, catalog: None
) -> None:
    reader = make_user(role="reader")

    response = client.post(
        "/api/v1/ai/metadata", json=_ai_payload(), headers=auth(reader)
    )

    assert response.status_code == 403


def test_ai_metadata_normalises_model_output(
    client: TestClient, catalog: None, fake_ai
) -> None:
    writer = make_user(role="author", name="Ada Lovelace")
    make_author(writer, name="Ada Lovelace")
    fake = fake_ai(json.dumps(VALID_METADATA))

    response = client.post(
        "/api/v1/ai/metadata", json=_ai_payload(), headers=auth(writer)
    )

    assert response.status_code == 200
    body = response.json()
    assert body["title"] == VALID_METADATA["title"]
    assert body["category"] == "artificial-intelligence"
    assert body["tags"] == ["Inference"]  # unknown tags are dropped
    assert body["readingLevel"] == "advanced"
    assert body["readingTimeMinutes"] == 7
    assert body["provider"] == "groq"
    assert fake.calls == 1


def test_ai_metadata_rejects_malformed_json(
    client: TestClient, catalog: None, fake_ai
) -> None:
    writer = make_user(role="author", name="Ada Lovelace")
    make_author(writer, name="Ada Lovelace")
    fake_ai("this is not json")

    response = client.post(
        "/api/v1/ai/metadata", json=_ai_payload(), headers=auth(writer)
    )

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "AI_INVALID_JSON"


def test_ai_metadata_is_rate_limited_per_account(
    client: TestClient, catalog: None, fake_ai
) -> None:
    writer = make_user(role="author", name="Ada Lovelace")
    make_author(writer, name="Ada Lovelace")
    fake_ai(json.dumps(VALID_METADATA))

    for _ in range(10):
        allowed = client.post(
            "/api/v1/ai/metadata", json=_ai_payload(), headers=auth(writer)
        )
        assert allowed.status_code == 200, allowed.text

    blocked = client.post(
        "/api/v1/ai/metadata", json=_ai_payload(), headers=auth(writer)
    )

    assert blocked.status_code == 429
    assert blocked.headers["retry-after"]


def test_ai_status_never_returns_the_key(client: TestClient) -> None:
    response = client.get("/api/v1/ai/status")

    assert response.status_code == 200
    body = response.json()
    assert "configured" in body
    assert "apiKey" not in body
    assert "geminiApiKey" not in body


def test_ai_metadata_rejects_an_oversized_draft(
    client: TestClient, catalog: None, fake_ai
) -> None:
    writer = make_user(role="author", name="Ada Lovelace")
    make_author(writer, name="Ada Lovelace")
    fake_ai(json.dumps(VALID_METADATA))
    payload = _ai_payload()
    payload["content"] = "A" * 20_001

    response = client.post(
        "/api/v1/ai/metadata", json=payload, headers=auth(writer)
    )

    assert response.status_code == 422


def test_article_summary_uses_the_article_ai_service(
    client: TestClient, catalog: None
) -> None:
    author = make_user(role="author", name="Ada Lovelace")
    make_author(author, name="Ada Lovelace")
    editor = make_user(role="editor", name="Editor")
    article = publish(client, create_article(client, author)["id"], editor)

    class FakeArticleAi:
        def summarize(self, _article, _style):
            return ArticleAiResponse(
                answer="A grounded summary.",
                sources=["Introduction"],
                model="fake-model",
            )

    app.dependency_overrides[get_article_ai_service] = lambda: FakeArticleAi()
    try:
        response = client.post(
            f"/api/v1/ai/articles/{article['slug']}/summarize",
            json={"style": "short"},
        )
    finally:
        app.dependency_overrides.pop(get_article_ai_service, None)

    assert response.status_code == 200
    assert response.json()["answer"] == "A grounded summary."
    assert response.json()["sources"] == ["Introduction"]


# ---------------------------------------------------------- admin bootstrap ---
def test_admin_bootstrap_creates_promotes_and_links_an_author_profile() -> None:
    settings = Settings(environment="development", password_min_length=12)
    with Session(engine) as db:
        result = bootstrap_admin(
            db,
            email="founder@techblog.local",
            name="Founder",
            password="a-very-strong-password",
            settings=settings,
        )
        db.commit()

        assert result.created is True
        assert result.author_profile_created is True
        assert result.author_slug

        user = db.get(User, uuid.UUID(result.user_id))
        assert user is not None
        assert user.role == "admin"
        assert user.email_verified is True

        again = bootstrap_admin(
            db,
            email="founder@techblog.local",
            name="Ignored",
            password="another-strong-password",
            settings=settings,
        )
        db.commit()
        assert again.created is False
        assert again.promoted is False
        assert again.author_profile_created is False


def test_admin_bootstrap_refuses_production() -> None:
    settings = Settings(environment="production", password_min_length=12)
    with Session(engine) as db:
        with pytest.raises(RuntimeError):
            bootstrap_admin(
                db,
                email="founder@techblog.local",
                name="Founder",
                password="a-very-strong-password",
                settings=settings,
            )
