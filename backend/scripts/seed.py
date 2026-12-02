"""Idempotent demo seed script for TechBlog.

Run from `backend/`:
    .\\TechBlog\\Scripts\\python.exe -m scripts.seed

Never deletes or resets existing user data; skips any record whose slug already exists.
"""

from __future__ import annotations

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select

# Allow `python scripts/seed.py` or `python -m scripts.seed` from `backend/`.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app.models  # noqa: F401
from app.database.connection import SessionLocal
from app.models.article import Article, ArticleStatus
from app.models.author import Author
from app.models.category import Category
from app.models.tag import Tag
from app.services.serializers import estimate_reading_time

CATEGORIES: list[tuple[str, str, str]] = [
    ("artificial-intelligence", "Artificial Intelligence", "Core AI architectures, reasoning systems, and evaluation."),
    ("generative-ai", "Generative AI", "LLMs, retrieval-augmented generation, and multimodal systems."),
    ("machine-learning", "Machine Learning", "Training pipelines, feature engineering, and classical ML."),
    ("web-development", "Web Development", "Modern frontend engineering, React, TypeScript, and web standards."),
    ("software-engineering", "Software Engineering", "System design, distributed consensus, and maintainable code."),
    ("python", "Python", "Async Python, FastAPI, typing, and runtime internals."),
    ("cloud-computing", "Cloud Computing", "Containers, serverless, and resilient cloud infrastructure."),
    ("devops", "DevOps", "CI/CD, observability, and deployment automation."),
    ("cybersecurity", "Cybersecurity", "Application security, auth, cryptography, and zero-trust."),
    ("emerging-tech", "Emerging Tech", "Local-first software, WebAssembly, and edge computing."),
]

TAGS: list[tuple[str, str]] = [
    ("llms", "LLMs"),
    ("rag", "RAG"),
    ("postgresql", "PostgreSQL"),
    ("fastapi", "FastAPI"),
    ("react", "React"),
    ("typescript", "TypeScript"),
    ("python", "Python"),
    ("kubernetes", "Kubernetes"),
    ("security", "Security"),
    ("distributed-systems", "Distributed Systems"),
]

AUTHORS: list[dict[str, str]] = [
    {
        "slug": "elena-lin",
        "name": "Elena Lin",
        "initials": "EL",
        "role": "Principal AI Systems Architect",
        "affiliation": "TechBlog Editorial",
        "bio": "Writes about LLM inference, retrieval pipelines, and deterministic backend architecture.",
    },
    {
        "slug": "marcus-vance",
        "name": "Marcus Vance",
        "initials": "MV",
        "role": "Staff Full-Stack Engineer",
        "affiliation": "TechBlog Editorial",
        "bio": "Focuses on TypeScript, PostgreSQL performance, and pragmatic web architecture.",
    },
]

ARTICLES: list[dict[str, object]] = [
    {
        "slug": "deterministic-rag-pipelines-with-postgresql",
        "title": "Designing Deterministic RAG Pipelines with PostgreSQL",
        "subtitle": "Combining hybrid full-text search and vector similarity without extra infrastructure.",
        "excerpt": "How to build a production-ready retrieval pipeline using PostgreSQL tsvector, embeddings, and reciprocal rank fusion.",
        "category": "generative-ai",
        "author": "elena-lin",
        "tags": ["RAG", "PostgreSQL", "LLMs"],
        "featured": True,
        "views": 1840,
        "likes": 94,
        "sections": [
            {
                "id": "why-postgresql",
                "heading": "Why PostgreSQL Is Enough for Most RAG Workloads",
                "paragraphs": [
                    "Teams often reach for a dedicated vector database before measuring their actual corpus size. For under a few million chunks, PostgreSQL keeps embeddings, metadata, and permissions in one ACID transaction.",
                    "Combining lexical search (tsvector + GIN) with semantic embeddings prevents exact identifier queries from failing.",
                ],
                "callout": "Keep retrieval and access control in the same database whenever possible.",
            },
            {
                "id": "hybrid-scoring",
                "heading": "Reciprocal Rank Fusion in Practice",
                "paragraphs": [
                    "Reciprocal Rank Fusion (RRF) merges lexical and vector rankings without needing to calibrate incompatible similarity scales.",
                ],
                "codeBlock": {
                    "filename": "rrf.py",
                    "language": "python",
                    "code": "def rrf_score(rank: int, k: int = 60) -> float:\n    return 1.0 / (k + rank)\n",
                },
            },
        ],
    },
    {
        "slug": "cookie-first-authentication-in-fastapi-and-react",
        "title": "Cookie-First Authentication in FastAPI and React",
        "subtitle": "Why HttpOnly cookies + double-submit CSRF beat localStorage JWTs.",
        "excerpt": "A practical guide to implementing rotating refresh tokens, CSRF protection, and seamless Axios retries.",
        "category": "cybersecurity",
        "author": "marcus-vance",
        "tags": ["FastAPI", "React", "Security"],
        "featured": True,
        "views": 1520,
        "likes": 81,
        "sections": [
            {
                "id": "xss-surface",
                "heading": "Eliminating Token Theft via XSS",
                "paragraphs": [
                    "Any token stored in localStorage can be exfiltrated by a single compromised third-party script. Moving access and refresh tokens into HttpOnly cookies removes JavaScript read access completely.",
                ],
                "callout": "Always pair HttpOnly auth cookies with Origin checks and a double-submit CSRF token.",
            },
            {
                "id": "refresh-rotation",
                "heading": "Single-Flight Refresh Rotation",
                "paragraphs": [
                    "When multiple parallel React Query requests hit 401 simultaneously, share a single refresh promise in your Axios interceptor so rotation only fires once.",
                ],
            },
        ],
    },
    {
        "slug": "structured-outputs-with-gemini-and-pydantic",
        "title": "Reliable Structured Outputs with Gemini and Pydantic",
        "subtitle": "Enforcing strict JSON schemas for production AI workflows.",
        "excerpt": "Use Pydantic models to validate LLM responses, handle retries cleanly, and eliminate brittle regex parsing.",
        "category": "artificial-intelligence",
        "author": "elena-lin",
        "tags": ["LLMs", "Python", "FastAPI"],
        "featured": False,
        "views": 1190,
        "likes": 67,
        "sections": [
            {
                "id": "schema-contracts",
                "heading": "Treat LLM Calls Like External APIs",
                "paragraphs": [
                    "Never trust raw markdown-wrapped JSON from a language model. Define a Pydantic schema up front and validate every response at the boundary.",
                ],
            },
        ],
    },
    {
        "slug": "type-safe-server-state-with-tanstack-query",
        "title": "Type-Safe Server State with TanStack Query and TypeScript",
        "subtitle": "Separating ephemeral UI state from cached API responses.",
        "excerpt": "How to structure query keys, optimistic updates, and Zustand stores without duplicating server data.",
        "category": "web-development",
        "author": "marcus-vance",
        "tags": ["React", "TypeScript"],
        "featured": False,
        "views": 980,
        "likes": 53,
        "sections": [
            {
                "id": "state-boundaries",
                "heading": "Server Cache vs. Client State",
                "paragraphs": [
                    "Keep fetched entities in TanStack Query and reserve Zustand for UI preferences or cross-route client state.",
                ],
            },
        ],
    },
    {
        "slug": "fastapi-dependency-injection-patterns",
        "title": "Pragmatic Dependency Injection in FastAPI",
        "subtitle": "Keeping routers thin and services testable without over-engineering.",
        "excerpt": "A clean pattern for wiring SQLAlchemy sessions, services, and auth dependencies in Python 3.11+.",
        "category": "python",
        "author": "elena-lin",
        "tags": ["Python", "FastAPI", "PostgreSQL"],
        "featured": False,
        "views": 1105,
        "likes": 60,
        "sections": [
            {
                "id": "annotated-deps",
                "heading": "Using Annotated Type Aliases",
                "paragraphs": [
                    "FastAPI's Annotated dependencies keep endpoint signatures readable while preserving full static type checking.",
                ],
                "codeBlock": {
                    "filename": "deps.py",
                    "language": "python",
                    "code": "SessionDep = Annotated[Session, Depends(get_db)]\n",
                },
            },
        ],
    },
    {
        "slug": "zero-downtime-alembic-migrations",
        "title": "Zero-Downtime Alembic Migrations in PostgreSQL",
        "subtitle": "Expand-and-contract patterns for evolving live schemas safely.",
        "excerpt": "Avoid table locks and broken deployments by splitting destructive schema changes into safe multi-step migrations.",
        "category": "software-engineering",
        "author": "marcus-vance",
        "tags": ["PostgreSQL", "Distributed Systems"],
        "featured": False,
        "views": 870,
        "likes": 45,
        "sections": [
            {
                "id": "expand-contract",
                "heading": "The Expand-and-Contract Rule",
                "paragraphs": [
                    "Add new nullable columns first, backfill in batches, deploy application code that writes both, and only then drop legacy columns.",
                ],
            },
        ],
    },
    {
        "slug": "evaluating-embedding-models-for-technical-docs",
        "title": "Evaluating Embedding Models for Technical Documentation",
        "subtitle": "Benchmarking recall@k on code snippets, error messages, and API references.",
        "excerpt": "Why generic semantic benchmarks don't tell the full story for developer-focused search and recommendations.",
        "category": "machine-learning",
        "author": "elena-lin",
        "tags": ["LLMs", "RAG", "Python"],
        "featured": False,
        "views": 740,
        "likes": 39,
        "sections": [
            {
                "id": "eval-sets",
                "heading": "Building a Domain Eval Set",
                "paragraphs": [
                    "Collect 50–100 real developer queries—including stack traces and symbol names—and measure Recall@5 before tuning chunk sizes.",
                ],
            },
        ],
    },
    {
        "slug": "containerizing-fastapi-and-vite-for-production",
        "title": "Containerizing FastAPI and Vite SPAs with Docker Compose",
        "subtitle": "Multi-stage builds, healthchecks, and non-root containers.",
        "excerpt": "A clean Docker Compose blueprint for serving a React/Vite frontend behind Nginx alongside FastAPI and PostgreSQL.",
        "category": "cloud-computing",
        "author": "marcus-vance",
        "tags": ["Kubernetes", "FastAPI", "React"],
        "featured": False,
        "views": 690,
        "likes": 34,
        "sections": [
            {
                "id": "healthchecks",
                "heading": "Healthchecks Before Traffic",
                "paragraphs": [
                    "Use `depends_on: condition: service_healthy` with `pg_isready` so the API container never crashes on cold database startup.",
                ],
            },
        ],
    },
]


def seed() -> None:
    db = SessionLocal()
    try:
        cat_map: dict[str, Category] = {}
        for slug, name, desc in CATEGORIES:
            cat = db.scalar(select(Category).where(Category.slug == slug))
            if cat is None:
                cat = Category(slug=slug, name=name, description=desc)
                db.add(cat)
                db.flush()
            cat_map[slug] = cat

        tag_map: dict[str, Tag] = {}
        for slug, name in TAGS:
            tag = db.scalar(select(Tag).where(Tag.slug == slug))
            if tag is None:
                tag = Tag(slug=slug, name=name)
                db.add(tag)
                db.flush()
            tag_map[name] = tag

        author_map: dict[str, Author] = {}
        for item in AUTHORS:
            author = db.scalar(select(Author).where(Author.slug == item["slug"]))
            if author is None:
                author = Author(**item)
                db.add(author)
                db.flush()
            author_map[item["slug"]] = author

        now = datetime.now(timezone.utc)
        inserted = 0
        for idx, item in enumerate(ARTICLES):
            slug = str(item["slug"])
            if db.scalar(select(Article).where(Article.slug == slug)) is not None:
                continue

            sections = item["sections"]  # type: ignore[assignment]
            article = Article(
                slug=slug,
                title=str(item["title"]),
                subtitle=str(item["subtitle"]),
                excerpt=str(item["excerpt"]),
                category_id=cat_map[str(item["category"])].id,
                author_id=author_map[str(item["author"])].id,
                sections=sections,
                status=ArticleStatus.PUBLISHED.value,
                reading_time_minutes=estimate_reading_time(sections),  # type: ignore[arg-type]
                views_count=int(item["views"]),  # type: ignore[arg-type]
                likes_count=int(item["likes"]),  # type: ignore[arg-type]
                is_featured=bool(item["featured"]),
                published_at=now - timedelta(days=idx * 2),
                tags=[tag_map[name] for name in item["tags"]],  # type: ignore[index]
            )
            db.add(article)
            inserted += 1

        db.commit()
        print(f"Seed complete: {inserted} new articles inserted (existing data preserved).")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
