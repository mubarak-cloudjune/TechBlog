"""Model → response mappers.

Routers never return ORM entities. Everything the API exposes is built here, so
no private column (search vector, password hash, account linkage) can leak by
accident, and the camelCase contract lives in one place.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from app.core.taxonomy import author_tone, category_tone, cover_illustration, short_name
from app.models.article import Article
from app.models.author import Author
from app.models.category import Category
from app.models.reading_history import ReadingHistory
from app.models.tag import Tag
from app.models.topic import Topic
from app.schemas.article import ArticleAuthor, ArticleResponse, ArticleSection
from app.schemas.author import AuthorResponse
from app.schemas.category import CategoryResponse
from app.schemas.reading_history import ReadingHistoryEntryResponse
from app.schemas.tag import TagResponse
from app.schemas.topic import TopicResponse


def format_compact(value: int) -> str:
    """`12400 -> "12.4K"`, matching the frontend's compact number formatting."""
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}".rstrip("0").rstrip(".") + "M"
    if value >= 1_000:
        return f"{value / 1_000:.1f}".rstrip("0").rstrip(".") + "K"
    return str(value)


def _sections(article: Article) -> list[ArticleSection]:
    return [ArticleSection.model_validate(section) for section in (article.sections or [])]


def article_to_response(article: Article, *, trending_rank: int | None = None) -> ArticleResponse:
    category: Category | None = article.category
    author: Author | None = article.author
    category_slug = category.slug if category else "uncategorized"

    return ArticleResponse(
        id=article.id,
        slug=article.slug,
        title=article.title,
        subtitle=article.subtitle or "",
        excerpt=article.excerpt or "",
        category=category_slug,
        category_id=article.category_id,
        category_label=category.name if category else "Uncategorized",
        tone=category_tone(category_slug),
        tags=[tag.name for tag in article.tags],
        tag_slugs=[tag.slug for tag in article.tags],
        author_id=article.author_id,
        author=(
            ArticleAuthor(
                id=author.id,
                slug=author.slug,
                name=author.name,
                initials=author.initials,
                role=author.role,
                avatar_url=author.avatar_url,
            )
            if author
            else None
        ),
        status=article.status,
        published_at=article.published_at,
        reading_time_minutes=article.reading_time_minutes,
        views_count=article.views_count,
        likes_count=article.likes_count,
        featured=article.is_featured,
        trending_rank=trending_rank,
        trending_delta=None,
        cover_illustration=cover_illustration(
            article.slug, category_slug, article.cover_illustration
        ),
        sections=_sections(article),
        created_at=article.created_at,
        updated_at=article.updated_at,
    )


def author_to_response(
    author: Author,
    *,
    articles_count: int = 0,
    total_reads: int = 0,
    followers_count: int = 0,
) -> AuthorResponse:
    socials: dict[str, Any] = author.social_links or {}
    return AuthorResponse(
        id=author.id,
        slug=author.slug,
        name=author.name,
        initials=author.initials,
        role=author.role or "",
        affiliation=author.affiliation or "",
        bio=author.bio or "",
        avatar_url=author.avatar_url,
        tone=author_tone(author.slug),
        articles_count=articles_count,
        total_reads=format_compact(total_reads),
        followers_count=followers_count,
        socials=socials,
        created_at=author.created_at,
    )


def category_to_response(category: Category, *, article_count: int = 0) -> CategoryResponse:
    return CategoryResponse(
        id=category.id,
        slug=category.slug,
        name=category.name,
        short_name=short_name(category.name),
        description=category.description or "",
        article_count=article_count,
        tone=category_tone(category.slug),
        featured_tags=[],
        created_at=category.created_at,
    )


def tag_to_response(tag: Tag, *, article_count: int = 0) -> TagResponse:
    return TagResponse(
        id=tag.id,
        slug=tag.slug,
        name=tag.name,
        article_count=article_count,
        created_at=tag.created_at,
    )


def topic_to_response(
    topic: Topic, *, followed_at: datetime | None = None
) -> TopicResponse:
    return TopicResponse(
        id=topic.id,
        slug=topic.slug,
        name=topic.name,
        description=topic.description or "",
        followed_at=followed_at.isoformat() if followed_at else None,
    )


def reading_history_to_response(
    entry: ReadingHistory, article: Article
) -> ReadingHistoryEntryResponse:
    """One history row plus the full article payload the reader UI renders."""
    return ReadingHistoryEntryResponse(
        article_id=entry.article_id,
        progress_percent=entry.progress_percent,
        completed=entry.completed,
        last_read_at=entry.last_read_at,
        article=article_to_response(article),
    )


def estimate_reading_time(sections: list[dict[str, Any]]) -> int:
    """Whole minutes at ~220 words per minute, never below 1."""
    words = 0
    for section in sections:
        words += len(str(section.get("heading", "")).split())
        for paragraph in section.get("paragraphs", []) or []:
            words += len(str(paragraph).split())
        callout = section.get("callout")
        if callout:
            words += len(str(callout).split())
        code = (section.get("codeBlock") or {}).get("code")
        if code:
            # Code is skimmed, not read: count it at a quarter rate.
            words += len(str(code).split()) // 4
    return max(1, round(words / 220))
