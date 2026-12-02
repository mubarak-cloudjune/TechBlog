"""Data access for articles: filtered listing, counting, search and loading.

Query design notes
------------------
* Every collection is eagerly loaded with `selectinload`, so a page of 12
  articles costs four queries (articles, authors, categories, tags) instead of
  one per row.
* Filters that target another table use `IN (subquery)` instead of a JOIN, which
  keeps the `COUNT(*)` for pagination exact (no duplicate rows from the
  many-to-many tag join).
* Search uses `websearch_to_tsquery` against the trigger-maintained
  `search_vector` on PostgreSQL. SQLite (tests) falls back to `ILIKE`.
"""

from __future__ import annotations

import uuid
from typing import Any, Literal, Sequence

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models.article import Article, ArticleStatus
from app.models.author import Author
from app.models.category import Category
from app.models.tag import Tag, article_tags

SortKey = Literal["latest", "oldest", "popular", "most_viewed", "updated"]

#: Weight of a like relative to one read in the trending score.
LIKE_WEIGHT = 5


def trending_score_expression():
    """`views_count + 5 * likes_count`: simple, explainable, index-friendly enough."""
    return Article.views_count + LIKE_WEIGHT * Article.likes_count


def eager_article_options() -> tuple[Any, ...]:
    """Loader options every article query needs before serialization.

    Shared with the reader repositories (bookmarks, likes, history) so no query
    ever triggers a lazy load per row.
    """
    return (
        selectinload(Article.category),
        selectinload(Article.author),
        selectinload(Article.tags),
    )


class ArticleRepository:
    def __init__(self, db: Session) -> None:
        self.db = db
        bind = db.get_bind()
        self.is_postgres = bind.dialect.name == "postgresql"

    # ---------------------------------------------------------------- loading
    @staticmethod
    def _eager() -> tuple[Any, ...]:
        return eager_article_options()

    def get_by_id(self, article_id: uuid.UUID) -> Article | None:
        return self.db.scalars(
            select(Article).options(*self._eager()).where(Article.id == article_id)
        ).first()

    def get_by_slug(self, slug: str) -> Article | None:
        return self.db.scalars(
            select(Article).options(*self._eager()).where(Article.slug == slug)
        ).first()

    def lock_by_id(self, article_id: uuid.UUID) -> Article | None:
        """Read the row with `SELECT ... FOR UPDATE` (no-op on SQLite).

        Used by the like endpoints so concurrent requests serialise on the
        article row before the counter is recomputed.
        """
        return self.db.scalars(
            select(Article).where(Article.id == article_id).with_for_update()
        ).first()

    def slug_exists(self, slug: str, *, exclude_id: uuid.UUID | None = None) -> bool:
        stmt = select(Article.id).where(Article.slug == slug)
        if exclude_id is not None:
            stmt = stmt.where(Article.id != exclude_id)
        return self.db.scalar(stmt) is not None

    # ------------------------------------------------------------- filtering
    def _tag_subquery(self, tag: str):
        return (
            select(article_tags.c.article_id)
            .join(Tag, Tag.id == article_tags.c.tag_id)
            .where(or_(Tag.slug == tag, func.lower(Tag.name) == tag.lower()))
        )

    def _search_clause(self, term: str):
        tag_matches = Article.id.in_(
            select(article_tags.c.article_id)
            .join(Tag, Tag.id == article_tags.c.tag_id)
            .where(Tag.name.ilike(f"%{term}%"))
        )
        if self.is_postgres:
            text_matches = Article.search_vector.op("@@")(func.websearch_to_tsquery("english", term))
        else:
            like = f"%{term}%"
            text_matches = or_(
                Article.title.ilike(like),
                Article.subtitle.ilike(like),
                Article.excerpt.ilike(like),
            )
        return or_(text_matches, tag_matches)

    def _conditions(
        self,
        *,
        published_only: bool,
        category: str | None = None,
        tag: str | None = None,
        author_id: uuid.UUID | None = None,
        author_slug: str | None = None,
        search: str | None = None,
        featured: bool | None = None,
        statuses: Sequence[str] | None = None,
    ) -> list[Any]:
        conditions: list[Any] = []
        if published_only:
            conditions.append(Article.status == ArticleStatus.PUBLISHED.value)
        if statuses:
            conditions.append(Article.status.in_(list(statuses)))
        if category:
            conditions.append(
                Article.category_id.in_(select(Category.id).where(Category.slug == category))
            )
        if author_id is not None:
            conditions.append(Article.author_id == author_id)
        if author_slug:
            conditions.append(
                Article.author_id.in_(select(Author.id).where(Author.slug == author_slug))
            )
        if tag:
            conditions.append(Article.id.in_(self._tag_subquery(tag)))
        if search:
            conditions.append(self._search_clause(search))
        if featured is not None:
            conditions.append(Article.is_featured.is_(featured))
        return conditions

    @staticmethod
    def _order(sort: SortKey) -> list[Any]:
        if sort == "oldest":
            return [Article.published_at.asc().nulls_last(), Article.created_at.asc()]
        if sort == "popular":
            return [
                Article.likes_count.desc(),
                Article.views_count.desc(),
                Article.published_at.desc().nulls_last(),
            ]
        if sort == "most_viewed":
            return [
                Article.views_count.desc(),
                Article.likes_count.desc(),
                Article.published_at.desc().nulls_last(),
            ]
        if sort == "updated":
            return [Article.updated_at.desc(), Article.created_at.desc()]
        return [Article.published_at.desc().nulls_last(), Article.created_at.desc()]

    def _list_statement(self, conditions: Sequence[Any], sort: SortKey) -> Select:
        return (
            select(Article)
            .options(*self._eager())
            .where(*conditions)
            .order_by(*self._order(sort))
        )

    def _count(self, conditions: Sequence[Any]) -> int:
        return int(
            self.db.scalar(select(func.count()).select_from(Article).where(*conditions)) or 0
        )

    def list_paginated(
        self,
        *,
        page: int,
        page_size: int,
        published_only: bool = True,
        sort: SortKey = "latest",
        category: str | None = None,
        tag: str | None = None,
        author_id: uuid.UUID | None = None,
        author_slug: str | None = None,
        search: str | None = None,
        featured: bool | None = None,
        statuses: Sequence[str] | None = None,
    ) -> tuple[list[Article], int]:
        conditions = self._conditions(
            published_only=published_only,
            category=category,
            tag=tag,
            author_id=author_id,
            author_slug=author_slug,
            search=search,
            featured=featured,
            statuses=statuses,
        )
        total = self._count(conditions)
        if total == 0:
            return [], 0
        stmt = self._list_statement(conditions, sort).offset((page - 1) * page_size).limit(page_size)
        return list(self.db.scalars(stmt).unique()), total

    def count_all(self) -> int:
        return int(self.db.scalar(select(func.count()).select_from(Article)) or 0)

    def counts_by_status(self) -> dict[str, int]:
        rows = self.db.execute(
            select(Article.status, func.count()).select_from(Article).group_by(Article.status)
        ).all()
        return {str(status): int(count) for status, count in rows}

    def recommendation_pool(self, *, limit: int = 400) -> list[Article]:
        """Published articles used by the deterministic recommender.

        Newest-first keeps the pool explainable and bounded; scoring happens in
        the service so the same article is ranked identically on every request.
        """
        stmt = (
            select(Article)
            .options(*self._eager())
            .where(Article.status == ArticleStatus.PUBLISHED.value)
            .order_by(Article.published_at.desc().nulls_last(), Article.created_at.desc())
            .limit(limit)
        )
        return list(self.db.scalars(stmt).unique())

    def trending(self, *, limit: int = 6) -> list[Article]:
        stmt = (
            select(Article)
            .options(*self._eager())
            .where(Article.status == ArticleStatus.PUBLISHED.value)
            .order_by(
                trending_score_expression().desc(),
                Article.published_at.desc().nulls_last(),
            )
            .limit(limit)
        )
        return list(self.db.scalars(stmt).unique())

    # ---------------------------------------------------------------- writes
    def create(self, **fields: Any) -> Article:
        article = Article(**fields)
        self.db.add(article)
        self.db.flush()
        return article

    def update(self, article: Article, changes: dict[str, Any]) -> Article:
        for field, value in changes.items():
            setattr(article, field, value)
        self.db.flush()
        return article

    def delete(self, article: Article) -> None:
        self.db.delete(article)
        self.db.flush()

    def refresh(self, article: Article) -> Article:
        self.db.refresh(article)
        return article
