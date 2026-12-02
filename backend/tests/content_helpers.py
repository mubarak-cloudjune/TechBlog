"""Helpers shared by the Phase 3 content tests.

Users are inserted directly with the right role (the API only ever creates
`reader`s) and authenticated with a bearer token, which keeps tests focused on
content rules. The cookie+CSRF flow is exercised separately in
`test_permissions.py`.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.core.taxonomy import slugify
from app.database.connection import engine
from app.models.article import Article
from app.models.author import Author
from app.models.category import Category
from app.models.tag import Tag
from app.models.topic import Topic
from app.models.user import User

PASSWORD = "correct-horse-battery-9"

CANONICAL = (
    ("artificial-intelligence", "Artificial Intelligence"),
    ("machine-learning", "Machine Learning"),
    ("python", "Python"),
    ("software-engineering", "Software Engineering"),
)
TAGS = ("Inference", "Transformers", "Testing")

#: The curated topics the Phase 4 migration seeds. The tests build their schema
#: with `create_all`, so they seed the same rows here.
TOPICS = (
    ("artificial-intelligence", "Artificial Intelligence", "Foundation models and inference"),
    ("generative-ai", "Generative AI", "RAG, agents and multimodal systems"),
    ("python", "Python", "Async runtimes and ML tooling"),
    ("react", "React", "Concurrent UI and state patterns"),
    ("javascript", "JavaScript & TypeScript", "V8 engines and type systems"),
    ("backend-development", "Backend Development", "APIs, queues and storage engines"),
    ("machine-learning", "Machine Learning", "Fine-tuning and training math"),
    ("cloud-computing", "Cloud Computing", "Edge isolates and multi-region topology"),
    ("devops", "DevOps", "eBPF, Kubernetes and telemetry"),
    ("system-design", "System Design", "Consensus, sharding and scale"),
    ("cybersecurity", "Cybersecurity", "Zero-trust and cryptography"),
    ("emerging-tech", "Emerging Tech", "WebGPU, formal verification and edge"),
)


def make_user(*, role: str = "reader", name: str = "Test User", email: str | None = None) -> User:
    address = email or f"{role}-{uuid.uuid4().hex[:8]}@example.com"
    with Session(engine) as session:
        user = User(
            name=name,
            email=address,
            hashed_password=hash_password(PASSWORD),
            role=role,
            email_verified=True,
            is_active=True,
        )
        session.add(user)
        session.commit()
        session.refresh(user)
        session.expunge(user)
        return user


def auth(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(subject=user.id)}"}


def make_author(
    user: User | None = None, *, name: str = "Ada Lovelace", slug: str | None = None
) -> Author:
    handle = slug or f"{slugify(name)}-{uuid.uuid4().hex[:6]}"
    with Session(engine) as session:
        author = Author(
            user_id=user.id if user else None,
            slug=handle,
            name=name,
            initials="".join(word[0].upper() for word in name.split()[:2]),
            role="Contributor",
            bio="Writes about systems.",
            social_links={},
        )
        session.add(author)
        session.commit()
        session.refresh(author)
        session.expunge(author)
        return author


def seed_catalog() -> None:
    """Insert the canonical categories and a few tags (the migration seeds the
    categories in PostgreSQL; tests build their schema with `create_all`)."""
    with Session(engine) as session:
        for slug, name in CANONICAL:
            if session.scalars(select(Category).where(Category.slug == slug)).first() is None:
                session.add(Category(slug=slug, name=name))
        for name in TAGS:
            if session.scalars(select(Tag).where(Tag.slug == slugify(name))).first() is None:
                session.add(Tag(name=name, slug=slugify(name)))
        session.commit()


def seed_topics() -> dict[str, uuid.UUID]:
    """Insert the curated topics; returns slug -> id."""
    with Session(engine) as session:
        for slug, name, description in TOPICS:
            if session.scalars(select(Topic).where(Topic.slug == slug)).first() is None:
                session.add(Topic(slug=slug, name=name, description=description))
        session.commit()
        return {
            topic.slug: topic.id
            for topic in session.scalars(select(Topic)).all()
        }


def published_article(client, author_user: User, editor: User, **overrides: Any) -> dict[str, Any]:
    """Create and publish an article through the real workflow endpoints."""
    article = create_article(client, author_user, **overrides)
    return publish(client, article["id"], editor)


def set_counts(article_id: uuid.UUID | str, *, views: int = 0, likes: int = 0) -> None:
    identifier = uuid.UUID(str(article_id))
    with Session(engine) as session:
        article = session.get(Article, identifier)
        assert article is not None
        article.views_count = views
        article.likes_count = likes
        session.commit()


def article_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "title": "Speculative Decoding at Scale",
        "subtitle": "Draft models, verification and rejected tokens",
        "excerpt": "How to make inference faster without changing the output.",
        "category": "artificial-intelligence",
        "tags": ["Inference"],
        "sections": [
            {
                "id": "section-1",
                "heading": "Introduction",
                "paragraphs": [
                    "First paragraph of the article.",
                    "Second paragraph of the article.",
                ],
                "callout": "An important point.",
            },
            {
                "id": "section-2",
                "heading": "Implementation",
                "paragraphs": ["Explanation of the implementation."],
                "codeBlock": {
                    "filename": "example.py",
                    "language": "python",
                    "code": "print('Hello Tech Blog')",
                },
            },
        ],
    }
    payload.update(overrides)
    return payload


def create_article(client, user: User, **overrides: Any) -> dict[str, Any]:
    response = client.post(
        "/api/v1/articles", json=article_payload(**overrides), headers=auth(user)
    )
    assert response.status_code == 201, response.text
    return response.json()


def publish(client, article_id: str, editor: User) -> dict[str, Any]:
    response = client.post(
        f"/api/v1/articles/{article_id}/publish", headers=auth(editor)
    )
    assert response.status_code == 200, response.text
    return response.json()
