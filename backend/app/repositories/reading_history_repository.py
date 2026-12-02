"""Data access for reading history.

Progress is stored with an upsert keyed on (user_id, article_id), so there is
never more than one row per reader/article pair. Progress is monotonic (a lower
report never reduces what is stored, matching the reader UI's behaviour) and
`completed` is sticky: once an article has been finished, a later partial scroll
does not un-complete it.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal, Sequence

from sqlalchemy import delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.models.article import Article
from app.models.reading_history import ReadingHistory
from app.repositories.article_repository import eager_article_options

HistorySort = Literal["recent", "oldest"]


class ReadingHistoryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.is_postgres = db.get_bind().dialect.name == "postgresql"

    # ---------------------------------------------------------------- writes
    def upsert(
        self,
        *,
        user_id: uuid.UUID,
        article_id: uuid.UUID,
        progress_percent: float,
        completed: bool,
        now: datetime,
    ) -> ReadingHistory:
        insert = pg_insert if self.is_postgres else sqlite_insert
        stmt = insert(ReadingHistory).values(
            user_id=user_id,
            article_id=article_id,
            progress_percent=progress_percent,
            completed=completed,
            last_read_at=now,
            created_at=now,
            updated_at=now,
        )
        # PostgreSQL has `greatest`, SQLite spells the scalar maximum `max`.
        progress = (
            func.greatest(
                ReadingHistory.progress_percent, stmt.excluded.progress_percent
            )
            if self.is_postgres
            else func.max(
                ReadingHistory.progress_percent, stmt.excluded.progress_percent
            )
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["user_id", "article_id"],
            set_={
                "progress_percent": progress,
                "completed": or_(
                    ReadingHistory.completed, stmt.excluded.completed
                ),
                "last_read_at": stmt.excluded.last_read_at,
                "updated_at": stmt.excluded.updated_at,
            },
        )
        self.db.execute(stmt)
        self.db.flush()

        entry = self.db.scalars(
            select(ReadingHistory)
            .where(
                ReadingHistory.user_id == user_id,
                ReadingHistory.article_id == article_id,
            )
            .execution_options(populate_existing=True)
        ).first()
        assert entry is not None  # the upsert above guarantees the row
        return entry

    def clear(self, user_id: uuid.UUID) -> int:
        result = self.db.execute(
            delete(ReadingHistory).where(ReadingHistory.user_id == user_id)
        )
        return int(result.rowcount or 0)

    # ----------------------------------------------------------------- reads
    def get(self, user_id: uuid.UUID, article_id: uuid.UUID) -> ReadingHistory | None:
        return self.db.scalars(
            select(ReadingHistory).where(
                ReadingHistory.user_id == user_id,
                ReadingHistory.article_id == article_id,
            )
        ).first()

    def list_entries(
        self,
        user_id: uuid.UUID,
        *,
        page: int,
        page_size: int,
        sort: HistorySort = "recent",
        visibility: Sequence[Any] = (),
    ) -> tuple[list[tuple[ReadingHistory, Article]], int]:
        conditions = [ReadingHistory.user_id == user_id, *visibility]
        total = int(
            self.db.scalar(
                select(func.count())
                .select_from(ReadingHistory)
                .join(Article, Article.id == ReadingHistory.article_id)
                .where(*conditions)
            )
            or 0
        )
        if total == 0:
            return [], 0

        order = (
            [ReadingHistory.last_read_at.asc(), ReadingHistory.id.asc()]
            if sort == "oldest"
            else [ReadingHistory.last_read_at.desc(), ReadingHistory.id.desc()]
        )
        stmt = (
            select(ReadingHistory, Article)
            .join(Article, Article.id == ReadingHistory.article_id)
            .options(*eager_article_options())
            .where(*conditions)
            .order_by(*order)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return [(row[0], row[1]) for row in self.db.execute(stmt).unique().all()], total

    def recent_entries(
        self, user_id: uuid.UUID, *, limit: int, visibility: Sequence[Any] = ()
    ) -> list[tuple[ReadingHistory, Article]]:
        stmt = (
            select(ReadingHistory, Article)
            .join(Article, Article.id == ReadingHistory.article_id)
            .options(*eager_article_options())
            .where(ReadingHistory.user_id == user_id, *visibility)
            .order_by(ReadingHistory.last_read_at.desc(), ReadingHistory.id.desc())
            .limit(limit)
        )
        return [(row[0], row[1]) for row in self.db.execute(stmt).unique().all()]

    def count_for_user(self, user_id: uuid.UUID) -> int:
        return int(
            self.db.scalar(
                select(func.count())
                .select_from(ReadingHistory)
                .where(ReadingHistory.user_id == user_id)
            )
            or 0
        )

    def completed_count(self, user_id: uuid.UUID) -> int:
        return int(
            self.db.scalar(
                select(func.count())
                .select_from(ReadingHistory)
                .where(
                    ReadingHistory.user_id == user_id,
                    ReadingHistory.completed.is_(True),
                )
            )
            or 0
        )
