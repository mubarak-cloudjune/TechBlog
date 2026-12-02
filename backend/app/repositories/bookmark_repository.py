"""Data access for bookmarks.

Inserts use the dialect's `ON CONFLICT DO NOTHING`, so a duplicate bookmark is a
no-op at the database level even when two requests race past the service check.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Literal, Sequence

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.models.article import Article
from app.models.bookmark import Bookmark
from app.repositories.article_repository import eager_article_options

BookmarkSort = Literal["recent", "oldest"]


class BookmarkRepository:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.is_postgres = db.get_bind().dialect.name == "postgresql"

    # ---------------------------------------------------------------- writes
    def add(self, user_id: uuid.UUID, article_id: uuid.UUID) -> bool:
        """Insert the bookmark; return False when it already existed."""
        insert = pg_insert if self.is_postgres else sqlite_insert
        stmt = (
            insert(Bookmark)
            # Explicit timestamp: SQLite's `CURRENT_TIMESTAMP` is second-resolution,
            # which would make "most recently bookmarked" ambiguous in tests.
            .values(
                user_id=user_id,
                article_id=article_id,
                created_at=datetime.now(timezone.utc),
            )
            .on_conflict_do_nothing(index_elements=["user_id", "article_id"])
        )
        return self.db.execute(stmt).rowcount == 1

    def remove(self, user_id: uuid.UUID, article_id: uuid.UUID) -> bool:
        result = self.db.execute(
            delete(Bookmark).where(
                Bookmark.user_id == user_id, Bookmark.article_id == article_id
            )
        )
        return result.rowcount > 0

    # ----------------------------------------------------------------- reads
    def exists(self, user_id: uuid.UUID, article_id: uuid.UUID) -> bool:
        return (
            self.db.scalar(
                select(Bookmark.id).where(
                    Bookmark.user_id == user_id, Bookmark.article_id == article_id
                )
            )
            is not None
        )

    def count_for_user(self, user_id: uuid.UUID) -> int:
        return int(
            self.db.scalar(
                select(func.count()).select_from(Bookmark).where(Bookmark.user_id == user_id)
            )
            or 0
        )

    def list_articles(
        self,
        user_id: uuid.UUID,
        *,
        page: int,
        page_size: int,
        sort: BookmarkSort = "recent",
        visibility: Sequence[Any] = (),
    ) -> tuple[list[Article], int]:
        conditions = [Bookmark.user_id == user_id, *visibility]
        total = int(
            self.db.scalar(
                select(func.count())
                .select_from(Bookmark)
                .join(Article, Article.id == Bookmark.article_id)
                .where(*conditions)
            )
            or 0
        )
        if total == 0:
            return [], 0

        order = (
            [Bookmark.created_at.asc(), Bookmark.id.asc()]
            if sort == "oldest"
            else [Bookmark.created_at.desc(), Bookmark.id.desc()]
        )
        stmt = (
            select(Article)
            .join(Bookmark, Bookmark.article_id == Article.id)
            .options(*eager_article_options())
            .where(*conditions)
            .order_by(*order)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(self.db.scalars(stmt).unique()), total

    def recent_articles(
        self, user_id: uuid.UUID, *, limit: int, visibility: Sequence[Any] = ()
    ) -> list[Article]:
        stmt = (
            select(Article)
            .join(Bookmark, Bookmark.article_id == Article.id)
            .options(*eager_article_options())
            .where(Bookmark.user_id == user_id, *visibility)
            .order_by(Bookmark.created_at.desc(), Bookmark.id.desc())
            .limit(limit)
        )
        return list(self.db.scalars(stmt).unique())
