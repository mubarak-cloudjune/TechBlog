"""Data access for author profiles.

Article counts and read totals are computed with a single grouped join
(`status = 'published'`), never with per-row queries.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.models.article import Article, ArticleStatus
from app.models.author import Author
from app.models.author_follower import author_followers


class AuthorRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ---------------------------------------------------------------- lookups
    def get_by_id(self, author_id: uuid.UUID) -> Author | None:
        return self.db.get(Author, author_id)

    def get_by_slug(self, slug: str) -> Author | None:
        return self.db.scalars(select(Author).where(Author.slug == slug)).first()

    def get_by_user_id(self, user_id: uuid.UUID) -> Author | None:
        return self.db.scalars(select(Author).where(Author.user_id == user_id)).first()

    def slug_exists(self, slug: str, *, exclude_id: uuid.UUID | None = None) -> bool:
        stmt = select(Author.id).where(Author.slug == slug)
        if exclude_id is not None:
            stmt = stmt.where(Author.id != exclude_id)
        return self.db.scalar(stmt) is not None

    # ------------------------------------------------------------------ stats
    def _stats_statement(self):
        # Correlated subquery: `followersCount` is derived from the follower
        # records, never stored or synthesised.
        followers_count = (
            select(func.count())
            .select_from(author_followers)
            .where(author_followers.c.author_id == Author.id)
            .correlate(Author)
            .scalar_subquery()
            .label("followers_count")
        )
        return (
            select(
                Author,
                func.count(Article.id).label("articles_count"),
                func.coalesce(func.sum(Article.views_count), 0).label("total_reads"),
                followers_count,
            )
            .outerjoin(
                Article,
                and_(
                    Article.author_id == Author.id,
                    Article.status == ArticleStatus.PUBLISHED.value,
                ),
            )
            .group_by(Author.id)
        )

    def list_with_stats(
        self, *, page: int, page_size: int, search: str | None = None
    ) -> tuple[list[tuple[Author, int, int, int]], int]:
        stmt = self._stats_statement()
        count_stmt = select(func.count()).select_from(Author)
        if search:
            predicate = or_(
                Author.name.ilike(f"%{search}%"),
                Author.role.ilike(f"%{search}%"),
                Author.affiliation.ilike(f"%{search}%"),
            )
            stmt = stmt.where(predicate)
            count_stmt = count_stmt.where(predicate)
        total = int(self.db.scalar(count_stmt) or 0)
        if total == 0:
            return [], 0
        stmt = stmt.order_by(Author.name.asc()).offset((page - 1) * page_size).limit(page_size)
        rows = [
            (row[0], int(row[1] or 0), int(row[2] or 0), int(row[3] or 0))
            for row in self.db.execute(stmt).all()
        ]
        return rows, total

    def count_all(self) -> int:
        return int(self.db.scalar(select(func.count()).select_from(Author)) or 0)

    def stats_for(
        self, author_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, tuple[int, int, int]]:
        """Batch version of `stats` for list endpoints — one query, no N+1."""
        if not author_ids:
            return {}
        rows = self.db.execute(
            self._stats_statement().where(Author.id.in_(author_ids))
        ).all()
        return {
            row[0].id: (int(row[1] or 0), int(row[2] or 0), int(row[3] or 0))
            for row in rows
        }

    def stats(self, author_id: uuid.UUID) -> tuple[int, int, int]:
        """`(published_articles, total_reads, followers)` for one author."""
        row = self.db.execute(
            self._stats_statement().where(Author.id == author_id)
        ).first()
        if row is None:
            return 0, 0, 0
        return int(row[1] or 0), int(row[2] or 0), int(row[3] or 0)

    # ---------------------------------------------------------------- writes
    def create(self, **fields: Any) -> Author:
        author = Author(**fields)
        self.db.add(author)
        self.db.flush()
        return author

    def update(self, author: Author, changes: dict[str, Any]) -> Author:
        for field, value in changes.items():
            setattr(author, field, value)
        self.db.flush()
        return author

    def delete(self, author: Author) -> None:
        self.db.delete(author)
        self.db.flush()
