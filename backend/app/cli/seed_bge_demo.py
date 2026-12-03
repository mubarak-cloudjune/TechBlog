"""Seed and evaluate an isolated BGE-M3 recommendation demonstration dataset.

Run from the backend directory:
    python -m app.cli.seed_bge_demo seed --confirm
    python -m app.cli.seed_bge_demo evaluate
    python -m app.cli.seed_bge_demo cleanup --confirm

Demo account password: ``DemoOnly-2026!``. These accounts use the reserved
``example.invalid`` domain and are for local demonstrations only.
"""

from __future__ import annotations

import argparse
import logging
import re
import sys
import uuid
from datetime import datetime, timedelta, timezone
from typing import TypeVar

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.cli.demo_content import ARTICLES, CATEGORIES, ArticleSeed
from app.core.security import hash_password
from app.database.connection import SessionLocal
from app.models.article import Article, ArticleStatus
from app.models.article_embedding import ArticleEmbedding
from app.models.author import Author
from app.models.author_follower import author_followers
from app.models.bookmark import Bookmark
from app.models.category import Category
from app.models.demo_seed_record import DemoSeedRecord
from app.models.like import ArticleLike
from app.models.reading_history import ReadingHistory
from app.models.tag import Tag, article_tags
from app.models.topic import Topic, user_topics
from app.models.user import User
from app.repositories.article_embedding_repository import ArticleEmbeddingRepository
from app.repositories.article_repository import ArticleRepository
from app.services.embedding_service import ArticleEmbeddingService
from app.services.recommendation_service import RecommendationService

DATASET = "bge-m3-techblog-v1"
DEMO_PASSWORD = "DemoOnly-2026!"
INTERACTION_TYPES = (
    "demo_like",
    "demo_bookmark",
    "demo_history",
    "demo_topic_follow",
    "demo_author_follow",
)
logger = logging.getLogger("techblog.demo_seed")

AUTHOR_PROFILES = (
    ("Maya Chen", "Staff engineer focused on retrieval systems and production AI."),
    ("Omar Haddad", "Cloud architect working on resilient, cost-aware platforms."),
    ("Priya Nair", "Security engineer specializing in identity and application defense."),
    ("Lucas Ferreira", "Site reliability engineer building observable delivery systems."),
    ("Nora Williams", "Research engineer studying evaluation and trustworthy models."),
    ("Ethan Brooks", "Python platform engineer focused on dependable data services."),
    ("Sofia Rossi", "Frontend engineer improving accessible reader experiences."),
    ("Kenji Sato", "Distributed systems engineer working on event-driven architecture."),
    ("Aisha Bello", "Machine learning engineer focused on ranking and evaluation."),
    ("Daniel Kim", "Developer tooling engineer focused on testing and release quality."),
)

# Each reader profile has different interests and interactions. The ordinal list
# is deliberately different from the set of followed topics/authors so semantic
# recommendations can find related work outside the exact interaction set.
READER_PROFILES = (
    {
        "name": "Demo Reader 01 - Retrieval Engineer",
        "topics": ("artificial-intelligence", "generative-ai", "machine-learning"),
        "authors": (0, 4, 8),
        "categories": ("artificial-intelligence", "generative-ai", "machine-learning"),
        "ordinals": (1, 2, 3, 4),
    },
    {
        "name": "Demo Reader 02 - Cloud Reliability",
        "topics": ("cloud-computing", "devops", "system-design"),
        "authors": (1, 3, 7),
        "categories": ("cloud-computing", "devops", "software-engineering"),
        "ordinals": (1, 2, 6, 8),
    },
    {
        "name": "Demo Reader 03 - Security",
        "topics": ("cybersecurity", "cloud-computing", "artificial-intelligence"),
        "authors": (2, 1, 0),
        "categories": ("cybersecurity", "cloud-computing", "artificial-intelligence"),
        "ordinals": (1, 2, 5, 6),
    },
    {
        "name": "Demo Reader 04 - Web Accessibility",
        "topics": ("javascript", "react", "system-design"),
        "authors": (6, 9, 5),
        "categories": ("web-development", "python", "software-engineering"),
        "ordinals": (1, 2, 3, 8),
    },
    {
        "name": "Demo Reader 05 - MLOps",
        "topics": ("machine-learning", "python", "cloud-computing"),
        "authors": (8, 5, 1),
        "categories": ("machine-learning", "python", "cloud-computing"),
        "ordinals": (1, 2, 5, 9),
    },
    {
        "name": "Demo Reader 06 - Delivery",
        "topics": ("devops", "cloud-computing", "system-design"),
        "authors": (3, 9, 7),
        "categories": ("devops", "cloud-computing", "emerging-tech"),
        "ordinals": (1, 2, 3, 7),
    },
    {
        "name": "Demo Reader 07 - Applied Generative AI",
        "topics": ("generative-ai", "artificial-intelligence", "cybersecurity"),
        "authors": (4, 0, 2),
        "categories": ("generative-ai", "artificial-intelligence", "cybersecurity"),
        "ordinals": (1, 2, 5, 8),
    },
    {
        "name": "Demo Reader 08 - Python Services",
        "topics": ("python", "system-design", "cloud-computing"),
        "authors": (5, 7, 1),
        "categories": ("python", "software-engineering", "cloud-computing"),
        "ordinals": (1, 2, 4, 5),
    },
    {
        "name": "Demo Reader 09 - Emerging Systems",
        "topics": ("emerging-tech", "machine-learning", "cybersecurity"),
        "authors": (7, 8, 2),
        "categories": ("emerging-tech", "machine-learning", "cybersecurity"),
        "ordinals": (1, 2, 3, 6),
    },
    {
        "name": "Demo Reader 10 - Architecture",
        "topics": ("system-design", "cloud-computing", "devops"),
        "authors": (9, 7, 3),
        "categories": ("software-engineering", "cloud-computing", "cybersecurity"),
        "ordinals": (1, 2, 4, 9),
    },
)

_Model = TypeVar("_Model", User, Author, Article)


def _record(db: Session, kind: str, key: str) -> DemoSeedRecord | None:
    return db.scalars(
        select(DemoSeedRecord).where(
            DemoSeedRecord.dataset == DATASET,
            DemoSeedRecord.record_type == kind,
            DemoSeedRecord.record_key == key,
        )
    ).first()


def _track(
    db: Session,
    *,
    kind: str,
    key: str,
    record_id: uuid.UUID,
) -> None:
    if _record(db, kind, key) is None:
        db.add(
            DemoSeedRecord(
                dataset=DATASET,
                record_type=kind,
                record_key=key,
                record_id=record_id,
            )
        )


def _owned_or_create(
    db: Session,
    *,
    kind: str,
    key: str,
    model: type[_Model],
    lookup_field: str,
    lookup_value: str,
    values: dict[str, object],
) -> _Model:
    manifest = _record(db, kind, key)
    if manifest is not None:
        row = db.get(model, manifest.record_id)
        if row is None:
            raise RuntimeError(f"Demo ownership record {kind}:{key} points to a missing row.")
        for field, value in values.items():
            setattr(row, field, value)
        return row

    existing = db.scalars(
        select(model).where(getattr(model, lookup_field) == lookup_value)
    ).first()
    if existing is not None:
        raise RuntimeError(
            f"Refusing to adopt existing {kind} {lookup_value!r}; "
            "it is not owned by this demo dataset."
        )
    row = model(**values)
    db.add(row)
    db.flush()
    _track(db, kind=kind, key=key, record_id=row.id)
    db.flush()
    return row


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:150]


def _ensure_category(db: Session, slug: str, name: str) -> Category:
    category = db.scalars(select(Category).where(Category.slug == slug)).first()
    if category is None:
        category = Category(slug=slug, name=name, description=f"DEMO CATEGORY - {name}")
        db.add(category)
        db.flush()
        _track(db, kind="category", key=slug, record_id=category.id)
        db.flush()
    elif category.name != name:
        raise RuntimeError(f"Existing category {slug!r} has unexpected name {category.name!r}.")
    return category


def _ensure_topic(db: Session, slug: str) -> Topic:
    topic = db.scalars(select(Topic).where(Topic.slug == slug)).first()
    if topic is None:
        raise RuntimeError(f"Required curated reader topic {slug!r} does not exist.")
    return topic


def _ensure_tag(db: Session, name: str) -> Tag:
    tag_slug = _slug(name)
    tag = db.scalars(select(Tag).where(Tag.slug == tag_slug)).first()
    if tag is not None:
        return tag
    if db.scalars(select(Tag).where(Tag.name == name)).first() is not None:
        raise RuntimeError(f"Existing tag {name!r} has a different slug; refusing to alter it.")
    tag = Tag(name=name, slug=tag_slug)
    db.add(tag)
    db.flush()
    _track(db, kind="tag", key=tag_slug, record_id=tag.id)
    db.flush()
    return tag


def _article_sections(seed: ArticleSeed) -> list[dict[str, object]]:
    return [
        {
            "id": "problem",
            "heading": "The engineering problem",
            "paragraphs": [seed.problem],
        },
        {
            "id": "approach",
            "heading": "A practical design",
            "paragraphs": [seed.design],
            "callout": f"Design principle: {seed.subtitle}",
        },
        {
            "id": "tradeoffs",
            "heading": "Trade-offs to make explicit",
            "paragraphs": [seed.tradeoff],
        },
        {
            "id": "evaluation",
            "heading": "How to evaluate the result",
            "paragraphs": [seed.evaluation],
        },
    ]


def _upsert_catalog(
    db: Session,
) -> tuple[dict[str, Category], list[Author], list[User]]:
    categories = {
        category.slug: _ensure_category(db, category.slug, category.name)
        for category in CATEGORIES
    }
    password_hash = hash_password(DEMO_PASSWORD)
    authors: list[Author] = []
    for index, (name, bio) in enumerate(AUTHOR_PROFILES, start=1):
        user = _owned_or_create(
            db,
            kind="author_user",
            key=f"author-{index:02d}",
            model=User,
            lookup_field="email",
            lookup_value=f"demo.author{index:02d}@example.invalid",
            values={
                "name": name,
                "username": f"demo_author_{index:02d}",
                "email": f"demo.author{index:02d}@example.invalid",
                "hashed_password": password_hash,
                "bio": f"DEMO ACCOUNT - {bio}",
                "role": "author",
                "email_verified": True,
                "is_active": True,
            },
        )
        author = _owned_or_create(
            db,
            kind="author",
            key=f"author-{index:02d}",
            model=Author,
            lookup_field="slug",
            lookup_value=f"demo-bge-{index:02d}",
            values={
                "user_id": user.id,
                "slug": f"demo-bge-{index:02d}",
                "name": name,
                "initials": "".join(part[0] for part in name.split()),
                "role": "Demo contributor",
                "affiliation": "Tech Blog semantic demo",
                "bio": f"Tech Blog semantic demo contributor. {bio}",
                "social_links": {},
            },
        )
        authors.append(author)

    readers: list[User] = []
    for index, profile in enumerate(READER_PROFILES, start=1):
        readers.append(
            _owned_or_create(
                db,
                kind="reader",
                key=f"reader-{index:02d}",
                model=User,
                lookup_field="email",
                lookup_value=f"demo.reader{index:02d}@example.invalid",
                values={
                    "name": str(profile["name"]),
                    "username": f"demo_reader_{index:02d}",
                    "email": f"demo.reader{index:02d}@example.invalid",
                    "hashed_password": password_hash,
                    "bio": "DEMO ACCOUNT - Synthetic reader profile for recommendation testing.",
                    "role": "reader",
                    "email_verified": True,
                    "is_active": True,
                },
            )
        )
    db.flush()
    return categories, authors, readers


def _upsert_articles(
    db: Session,
    categories: dict[str, Category],
    authors: list[Author],
) -> list[Article]:
    articles: list[Article] = []
    base_time = datetime.now(timezone.utc)
    for seed in ARTICLES:
        key = f"{seed.category_slug}-{seed.ordinal:02d}"
        author = authors[(seed.ordinal - 1) % len(authors)]
        article = _owned_or_create(
            db,
            kind="article",
            key=key,
            model=Article,
            lookup_field="slug",
            lookup_value=f"demo-bge-{key}",
            values={
                "slug": f"demo-bge-{key}",
                "title": seed.title,
                "subtitle": seed.subtitle,
                "excerpt": seed.problem,
                "category_id": categories[seed.category_slug].id,
                "author_id": author.id,
                "sections": _article_sections(seed),
                "status": ArticleStatus.PUBLISHED.value,
                "reading_time_minutes": 5,
                "views_count": 800 + ((seed.ordinal * 311 + len(seed.category_slug) * 97) % 8900),
                "likes_count": 0,
                "is_featured": False,
                "published_at": base_time - timedelta(days=(seed.ordinal * 3) % 75),
            },
        )
        article.category = categories[seed.category_slug]
        article.author = author
        article.tags = [_ensure_tag(db, name) for name in seed.tags]
        articles.append(article)
    db.flush()
    return articles


def _owned_interactions(db: Session) -> list[DemoSeedRecord]:
    return list(
        db.scalars(
            select(DemoSeedRecord).where(
                DemoSeedRecord.dataset == DATASET,
                DemoSeedRecord.record_type.in_(INTERACTION_TYPES),
            )
        )
    )


def _delete_owned_interactions(db: Session) -> None:
    records = _owned_interactions(db)
    for record in records:
        parts = record.record_key.split(":")
        if record.record_type in {"demo_like", "demo_bookmark", "demo_history"}:
            if len(parts) != 2:
                raise RuntimeError(f"Invalid owned interaction key: {record.record_key}")
            user_id, article_id = (uuid.UUID(part) for part in parts)
            model = {
                "demo_like": ArticleLike,
                "demo_bookmark": Bookmark,
                "demo_history": ReadingHistory,
            }[record.record_type]
            db.execute(
                delete(model).where(
                    model.user_id == user_id,
                    model.article_id == article_id,
                )
            )
        elif record.record_type == "demo_topic_follow":
            user_id, topic_id = (uuid.UUID(part) for part in parts)
            db.execute(
                delete(user_topics).where(
                    user_topics.c.user_id == user_id,
                    user_topics.c.topic_id == topic_id,
                )
            )
        elif record.record_type == "demo_author_follow":
            user_id, author_id = (uuid.UUID(part) for part in parts)
            db.execute(
                delete(author_followers).where(
                    author_followers.c.user_id == user_id,
                    author_followers.c.author_id == author_id,
                )
            )
    if records:
        db.execute(
            delete(DemoSeedRecord).where(
                DemoSeedRecord.id.in_([record.id for record in records])
            )
        )


def _replace_demo_interactions(
    db: Session,
    readers: list[User],
    authors: list[Author],
    articles: list[Article],
) -> None:
    _delete_owned_interactions(db)
    articles_by_category = {
        category.slug: [
            article for article in articles if article.category.slug == category.slug
        ]
        for category in CATEGORIES
    }
    author_ids = {index: author.id for index, author in enumerate(authors)}

    def own_pair(kind: str, user_id: uuid.UUID, other_id: uuid.UUID) -> None:
        key = f"{user_id}:{other_id}"
        _track(
            db,
            kind=kind,
            key=key,
            record_id=uuid.uuid5(uuid.NAMESPACE_URL, f"{DATASET}:{kind}:{key}"),
        )

    for reader, profile in zip(readers, READER_PROFILES, strict=True):
        for topic_slug in profile["topics"]:
            topic = _ensure_topic(db, str(topic_slug))
            db.execute(user_topics.insert().values(user_id=reader.id, topic_id=topic.id))
            own_pair("demo_topic_follow", reader.id, topic.id)
        for author_index in profile["authors"]:
            author_id = author_ids[int(author_index)]
            db.execute(
                author_followers.insert().values(user_id=reader.id, author_id=author_id)
            )
            own_pair("demo_author_follow", reader.id, author_id)

        interest_articles = [
            article
            for category_slug in profile["categories"]
            for article in articles_by_category[category_slug]
        ]
        ordinal_set = set(profile["ordinals"])
        preferred = [
            article
            for seed, article in zip(ARTICLES, articles, strict=True)
            if article.category.slug in profile["categories"]
            and seed.ordinal in ordinal_set
        ]
        # Mix exact-topic and neighboring-category evidence into each profile.
        activity = preferred + [
            article for article in interest_articles if article not in preferred
        ]
        liked = activity[:8]
        bookmarked = activity[4:10]
        history = activity[8:18]
        for article in liked:
            db.add(ArticleLike(user_id=reader.id, article_id=article.id))
            own_pair("demo_like", reader.id, article.id)
        for article in bookmarked:
            db.add(Bookmark(user_id=reader.id, article_id=article.id))
            own_pair("demo_bookmark", reader.id, article.id)
        for index, article in enumerate(history):
            db.add(
                ReadingHistory(
                    user_id=reader.id,
                    article_id=article.id,
                    progress_percent=100.0 if index % 3 == 0 else 35.0 + index * 4,
                    completed=index % 3 == 0,
                    last_read_at=datetime.now(timezone.utc) - timedelta(days=index),
                    created_at=datetime.now(timezone.utc) - timedelta(days=index),
                    updated_at=datetime.now(timezone.utc) - timedelta(days=index),
                )
            )
            own_pair("demo_history", reader.id, article.id)
    db.flush()

    for article in articles:
        article.likes_count = int(
            db.scalar(
                select(func.count())
                .select_from(ArticleLike)
                .where(ArticleLike.article_id == article.id)
            )
            or 0
        )
    db.flush()


def _assert_safe_environment(db: Session) -> None:
    from app.core.config import get_settings

    settings = get_settings()
    if settings.environment != "development":
        raise RuntimeError(
            "Demo seeding is restricted to ENVIRONMENT=development; "
            "it will not run against staging or production."
        )
    if db.get_bind().dialect.name != "postgresql":
        raise RuntimeError("The BGE-M3 demo requires PostgreSQL with pgvector.")
    if not settings.embedding_enabled:
        raise RuntimeError("Set EMBEDDING_ENABLED=true to generate real BGE-M3 vectors.")
    if settings.embedding_model != "BAAI/bge-m3" or settings.embedding_dimension != 1024:
        raise RuntimeError("Expected BAAI/bge-m3 with 1024 dimensions.")


def seed() -> int:
    with SessionLocal() as db:
        _assert_safe_environment(db)
        categories, authors, readers = _upsert_catalog(db)
        articles = _upsert_articles(db, categories, authors)
        _replace_demo_interactions(db, readers, authors, articles)
        db.commit()
        print(
            "Upserted 10 demo author accounts, 10 demo readers, 100 published articles, "
            "and isolated reader interactions."
        )
        print("Generating real BAAI/bge-m3 section vectors; this may take several minutes.")

        embedding_service = ArticleEmbeddingService(db)
        failed = [
            article.slug
            for article in articles
            if not embedding_service.refresh_article(article)
        ]
        if failed:
            raise RuntimeError(
                f"Embedding generation failed for {len(failed)} articles: "
                + ", ".join(failed[:10])
            )
        stored = int(
            db.scalar(
                select(func.count())
                .select_from(ArticleEmbedding)
                .where(ArticleEmbedding.article_id.in_([article.id for article in articles]))
            )
            or 0
        )
        print(f"Generated and stored {stored} BGE-M3 section embeddings.")
    return 0


def evaluate() -> int:
    with SessionLocal() as db:
        if db.get_bind().dialect.name != "postgresql":
            raise RuntimeError("Recommendation evaluation requires PostgreSQL with pgvector.")
        demo_readers = list(
            db.scalars(
                select(DemoSeedRecord)
                .where(
                    DemoSeedRecord.dataset == DATASET,
                    DemoSeedRecord.record_type == "reader",
                )
                .order_by(DemoSeedRecord.record_key)
            )
        )
        if len(demo_readers) != 10:
            raise RuntimeError("Seed the demo dataset first; exactly 10 owned readers are expected.")
        article_repo = ArticleRepository(db)
        embedding_repo = ArticleEmbeddingRepository(db)
        recommender = RecommendationService(db)
        pool = article_repo.recommendation_pool(limit=400)
        if len(pool) < 100:
            raise RuntimeError(f"Expected at least 100 published candidates, found {len(pool)}.")

        for reader_record in demo_readers[:3]:
            reader = db.get(User, reader_record.record_id)
            if reader is None:
                raise RuntimeError(f"Demo reader {reader_record.record_key} is missing.")
            profile = recommender._build_profile(reader)
            if profile.semantic_vector is None:
                raise RuntimeError(f"{reader.name} has no embedding-backed reader profile.")
            semantic = embedding_repo.semantic_scores(
                {article.id for article in pool},
                profile.semantic_vector,
                model_name="BAAI/bge-m3",
            )
            ranked = recommender.recommend(reader, page=1, page_size=10)
            popularity = sorted(
                pool,
                key=lambda article: (
                    -(article.views_count + 5 * article.likes_count),
                    -(article.published_at.timestamp() if article.published_at else 0),
                ),
            )[:10]
            interest = set(READER_PROFILES[int(reader_record.record_key[-2:]) - 1]["categories"])
            hybrid_hits = sum(item.article.category in interest for item in ranked.items)
            popular_hits = sum(article.category.slug in interest for article in popularity)
            print(f"\n{reader.name}")
            print(
                f"  Interest-category precision@10: hybrid={hybrid_hits / 10:.2f} "
                f"({hybrid_hits}/10), popularity={popular_hits / 10:.2f} ({popular_hits}/10)"
            )
            print("  Hybrid recommendation ranking (cosine similarity, blended score):")
            for position, item in enumerate(ranked.items, start=1):
                article_id = uuid.UUID(str(item.article.id))
                cosine = semantic.get(article_id, 0.0)
                print(
                    f"    {position:2}. {item.article.title} "
                    f"| cosine={cosine:.4f} | hybrid={item.score:.2f}"
                )
            print("  Popularity fallback (views + 5 x likes):")
            for position, article in enumerate(popularity, start=1):
                score = article.views_count + 5 * article.likes_count
                print(f"    {position:2}. {article.title} | popularity={score}")
    return 0


def cleanup() -> int:
    with SessionLocal() as db:
        if db.get_bind().dialect.name != "postgresql":
            raise RuntimeError("Demo cleanup requires PostgreSQL.")
        records = list(
            db.scalars(
                select(DemoSeedRecord).where(DemoSeedRecord.dataset == DATASET)
            )
        )
        if not records:
            print("No explicitly owned demo records found; nothing removed.")
            return 0

        by_type: dict[str, set[uuid.UUID]] = {}
        for record in records:
            by_type.setdefault(record.record_type, set()).add(record.record_id)
        article_ids = by_type.get("article", set())
        author_ids = by_type.get("author", set())
        account_ids = by_type.get("author_user", set()) | by_type.get("reader", set())

        def has_external_row(statement) -> bool:
            return db.scalar(statement.limit(1)) is not None

        # A demo account may have been used during a live walkthrough. Refuse
        # cleanup rather than cascading away any activity involving real records.
        if article_ids:
            for model in (ArticleLike, Bookmark, ReadingHistory):
                if has_external_row(
                    select(model.id)
                    .join(User, User.id == model.user_id)
                    .where(
                        model.article_id.in_(article_ids),
                        model.user_id.not_in(account_ids) if account_ids else True,
                    )
                ):
                    raise RuntimeError(
                        "A non-demo account interacted with demo content; cleanup "
                        "was stopped to preserve that user's data."
                    )
        if author_ids and has_external_row(
            select(author_followers.c.user_id).where(
                author_followers.c.author_id.in_(author_ids),
                author_followers.c.user_id.not_in(account_ids) if account_ids else True,
            )
        ):
            raise RuntimeError(
                "A non-demo account follows a demo author; cleanup was stopped "
                "to preserve that user's data."
            )
        if account_ids:
            real_article = select(Article.id).where(Article.id.not_in(article_ids)) if article_ids else select(Article.id)
            for model in (ArticleLike, Bookmark, ReadingHistory):
                if has_external_row(
                    select(model.id).where(
                        model.user_id.in_(account_ids),
                        model.article_id.in_(real_article),
                    )
                ):
                    raise RuntimeError(
                        "A demo account interacted with non-demo content; cleanup "
                        "was stopped to preserve those records."
                    )
            real_author = select(Author.id).where(Author.id.not_in(author_ids)) if author_ids else select(Author.id)
            if has_external_row(
                select(author_followers.c.author_id).where(
                    author_followers.c.user_id.in_(account_ids),
                    author_followers.c.author_id.in_(real_author),
                )
            ):
                raise RuntimeError(
                    "A demo account follows a non-demo author; cleanup was stopped "
                    "to preserve that relationship."
                )

        _delete_owned_interactions(db)
        if article_ids:
            db.execute(delete(ArticleEmbedding).where(ArticleEmbedding.article_id.in_(article_ids)))
            db.execute(delete(article_tags).where(article_tags.c.article_id.in_(article_ids)))
            db.execute(delete(Article).where(Article.id.in_(article_ids)))

        # Remove only owned taxonomy rows that no non-demo article currently uses.
        for tag_id in by_type.get("tag", set()):
            linked = db.scalar(
                select(article_tags.c.article_id)
                .where(article_tags.c.tag_id == tag_id)
                .limit(1)
            )
            if linked is None:
                db.execute(delete(Tag).where(Tag.id == tag_id))
        for category_id in by_type.get("category", set()):
            used = db.scalar(
                select(Article.id).where(Article.category_id == category_id).limit(1)
            )
            if used is None:
                db.execute(delete(Category).where(Category.id == category_id))

        if author_ids:
            db.execute(delete(Author).where(Author.id.in_(author_ids)))
        if account_ids:
            db.execute(delete(User).where(User.id.in_(account_ids)))
        db.execute(delete(DemoSeedRecord).where(DemoSeedRecord.dataset == DATASET))
        db.commit()
        print(
            f"Removed manifest-owned demo content: {len(article_ids)} articles, "
            f"{len(author_ids)} author profiles, {len(account_ids)} accounts. "
            "Shared taxonomy is retained if any non-demo article still uses it."
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    seed_parser = commands.add_parser("seed", help="Upsert demo content and real BGE-M3 vectors.")
    seed_parser.add_argument("--confirm", action="store_true", help="Confirm local demo seeding.")
    commands.add_parser("evaluate", help="Compare semantic recommendations with popularity.")
    cleanup_parser = commands.add_parser("cleanup", help="Remove only manifest-owned demo records.")
    cleanup_parser.add_argument("--confirm", action="store_true", help="Confirm demo-only cleanup.")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    if args.command in {"seed", "cleanup"} and not args.confirm:
        parser.error(f"{args.command} requires --confirm.")
    try:
        if args.command == "seed":
            return seed()
        if args.command == "evaluate":
            return evaluate()
        return cleanup()
    except Exception as exc:
        logger.exception("BGE-M3 demo command failed")
        print(f"Demo command failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
