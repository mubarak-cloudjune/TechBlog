"""Data access for author follows and follower counts."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session

from app.models.author import Author
from app.models.author_follower import author_followers


class FollowRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ----------------------------------------------------------------- reads
    def is_following(self, user_id: uuid.UUID, author_id: uuid.UUID) -> bool:
        return (
            self.db.scalar(
                select(author_followers.c.author_id).where(
                    author_followers.c.user_id == user_id,
                    author_followers.c.author_id == author_id,
                )
            )
            is not None
        )

    def followers_count(self, author_id: uuid.UUID) -> int:
        return int(
            self.db.scalar(
                select(func.count())
                .select_from(author_followers)
                .where(author_followers.c.author_id == author_id)
            )
            or 0
        )

    def count_for_user(self, user_id: uuid.UUID) -> int:
        return int(
            self.db.scalar(
                select(func.count())
                .select_from(author_followers)
                .where(author_followers.c.user_id == user_id)
            )
            or 0
        )

    def followed_authors(self, user_id: uuid.UUID) -> list[tuple[Author, datetime]]:
        stmt = (
            select(Author, author_followers.c.created_at)
            .join(author_followers, author_followers.c.author_id == Author.id)
            .where(author_followers.c.user_id == user_id)
            .order_by(Author.name.asc())
        )
        return [(row[0], row[1]) for row in self.db.execute(stmt).all()]

    # ---------------------------------------------------------------- writes
    def follow(self, user_id: uuid.UUID, author_id: uuid.UUID) -> bool:
        """Insert the follow; return False when it already existed."""
        if self.is_following(user_id, author_id):
            return False
        self.db.execute(
            insert(author_followers).values(user_id=user_id, author_id=author_id)
        )
        self.db.flush()
        return True

    def unfollow(self, user_id: uuid.UUID, author_id: uuid.UUID) -> bool:
        result = self.db.execute(
            delete(author_followers).where(
                author_followers.c.user_id == user_id,
                author_followers.c.author_id == author_id,
            )
        )
        return result.rowcount > 0
