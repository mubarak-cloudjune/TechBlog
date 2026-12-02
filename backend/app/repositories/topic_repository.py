"""Data access for topics and a reader's followed topics."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Iterable

from sqlalchemy import delete, func, insert, select
from sqlalchemy.orm import Session

from app.models.topic import Topic, user_topics


class TopicRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ----------------------------------------------------------------- reads
    def list_all(self) -> list[Topic]:
        return list(self.db.scalars(select(Topic).order_by(Topic.name.asc())))

    def get_by_id(self, topic_id: uuid.UUID) -> Topic | None:
        return self.db.get(Topic, topic_id)

    def get_by_slug(self, slug: str) -> Topic | None:
        return self.db.scalars(select(Topic).where(Topic.slug == slug)).first()

    def resolve(
        self, *, topic_ids: Iterable[uuid.UUID] = (), topic_slugs: Iterable[str] = ()
    ) -> tuple[list[Topic], list[str]]:
        """Map ids/slugs to topics, keeping the caller's order and dropping duplicates.

        Returns `(found, missing)` where `missing` holds the unknown identifiers
        so the caller can reject the whole request with a precise message.
        """
        found: list[Topic] = []
        missing: list[str] = []
        seen: set[uuid.UUID] = set()

        for topic_id in topic_ids:
            topic = self.get_by_id(topic_id)
            if topic is None:
                missing.append(str(topic_id))
            elif topic.id not in seen:
                seen.add(topic.id)
                found.append(topic)

        for raw_slug in topic_slugs:
            slug = raw_slug.strip()
            if not slug:
                continue
            topic = self.get_by_slug(slug)
            if topic is None:
                missing.append(slug)
            elif topic.id not in seen:
                seen.add(topic.id)
                found.append(topic)

        return found, missing

    def user_topics(self, user_id: uuid.UUID) -> list[tuple[Topic, datetime]]:
        stmt = (
            select(Topic, user_topics.c.created_at)
            .join(user_topics, user_topics.c.topic_id == Topic.id)
            .where(user_topics.c.user_id == user_id)
            .order_by(Topic.name.asc())
        )
        return [(row[0], row[1]) for row in self.db.execute(stmt).all()]

    def user_topic_ids(self, user_id: uuid.UUID) -> set[uuid.UUID]:
        return set(
            self.db.scalars(
                select(user_topics.c.topic_id).where(user_topics.c.user_id == user_id)
            )
        )

    def is_followed(self, user_id: uuid.UUID, topic_id: uuid.UUID) -> bool:
        return (
            self.db.scalar(
                select(user_topics.c.topic_id).where(
                    user_topics.c.user_id == user_id,
                    user_topics.c.topic_id == topic_id,
                )
            )
            is not None
        )

    def count_for_user(self, user_id: uuid.UUID) -> int:
        return int(
            self.db.scalar(
                select(func.count())
                .select_from(user_topics)
                .where(user_topics.c.user_id == user_id)
            )
            or 0
        )

    # ---------------------------------------------------------------- writes
    def replace_for_user(self, user_id: uuid.UUID, topic_ids: Iterable[uuid.UUID]) -> None:
        """Replace the selection in one transaction (delete + bulk insert)."""
        unique_ids = list(dict.fromkeys(topic_ids))
        self.db.execute(delete(user_topics).where(user_topics.c.user_id == user_id))
        if unique_ids:
            self.db.execute(
                insert(user_topics),
                [{"user_id": user_id, "topic_id": topic_id} for topic_id in unique_ids],
            )
        self.db.flush()

    def follow(self, user_id: uuid.UUID, topic_id: uuid.UUID) -> bool:
        """Insert the link; return False when it already existed."""
        if self.is_followed(user_id, topic_id):
            return False
        self.db.execute(
            insert(user_topics).values(user_id=user_id, topic_id=topic_id)
        )
        self.db.flush()
        return True

    def unfollow(self, user_id: uuid.UUID, topic_id: uuid.UUID) -> bool:
        result = self.db.execute(
            delete(user_topics).where(
                user_topics.c.user_id == user_id,
                user_topics.c.topic_id == topic_id,
            )
        )
        return result.rowcount > 0
