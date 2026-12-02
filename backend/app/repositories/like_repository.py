"""Data access for article likes and the denormalised `articles.likes_count`.

`recount` recomputes the counter from the `likes` table and writes it in the
caller's transaction. The service locks the article row first, so two concurrent
likes are serialised and can never leave the counter off by one.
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
from app.models.like import ArticleLike
from app.repositories.article_repository import eager_article_options

LikeSort = Literal["recent", "oldest"]


class LikeRepository:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.is_postgres = db.get_bind().dialect.name == "postgresql"

    # ---------------------------------------------------------------- writes
    def add(self, user_id: uuid.UUID, article_id: uuid.UUID) -> bool:
        """Insert the like; return False when it already existed."""
        insert = pg_insert if self.is_postgres else sqlite_insert
        stmt = (
            insert(ArticleLike)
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
            delete(ArticleLike).where(
                ArticleLike.user_id == user_id, ArticleLike.article_id == article_id
            )
        )
        return result.rowcount > 0

    def recount(self, article: Article) -> int:
        """Recompute `articles.likes_count` from the likes table (transactional)."""
        count = int(
            self.db.scalar(
                select(func.count())
                .select_from(ArticleLike)
                .where(ArticleLike.article_id == article.id)
            )
            or 0
        )
        article.likes_count = count
        self.db.flush()
        return count

    # ----------------------------------------------------------------- reads
    def exists(self, user_id: uuid.UUID, article_id: uuid.UUID) -> bool:
        return (
            self.db.scalar(
                select(ArticleLike.id).where(
                    ArticleLike.user_id == user_id, ArticleLike.article_id == article_id
                )
            )
            is not None
        )

    def count_for_article(self, article_id: uuid.UUID) -> int:
        return int(
            self.db.scalar(
                select(func.count())
                .select_from(ArticleLike)
                .where(ArticleLike.article_id == article_id)
            )
            or 0
        )

    def count_for_user(self, user_id: uuid.UUID) -> int:
        return int(
            self.db.scalar(
                select(func.count())
                .select_from(ArticleLike)
                .where(ArticleLike.user_id == user_id)
            )
            or 0
        )

    def list_articles(
        self,
        user_id: uuid.UUID,
        *,
        page: int,
        page_size: int,
        sort: LikeSort = "recent",
        visibility: Sequence[Any] = (),
    ) -> tuple[list[Article], int]:
        conditions = [ArticleLike.user_id == user_id, *visibility]
        total = int(
            self.db.scalar(
                select(func.count())
                .select_from(ArticleLike)
                .join(Article, Article.id == ArticleLike.article_id)
                .where(*conditions)
            )
            or 0
        )
        if total == 0:
            return [], 0

        order = (
            [ArticleLike.created_at.asc(), ArticleLike.id.asc()]
            if sort == "oldest"
            else [ArticleLike.created_at.desc(), ArticleLike.id.desc()]
        )
        stmt = (
            select(Article)
            .join(ArticleLike, ArticleLike.article_id == Article.id)
            .options(*eager_article_options())
            .where(*conditions)
            .order_by(*order)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(self.db.scalars(stmt).unique()), total
