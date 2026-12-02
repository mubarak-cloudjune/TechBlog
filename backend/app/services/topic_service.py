"""Topic discovery and a reader's persistent interest selection.

Topics are curated (seeded by the Phase 4 migration); this service never creates
them. Replace is transactional: the old selection is deleted and the new one
inserted in the same commit, so a failure leaves the previous selection intact.
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ValidationAppError
from app.models.user import User
from app.repositories.topic_repository import TopicRepository
from app.schemas.topic import TopicPreferencesRequest, TopicResponse
from app.services.serializers import topic_to_response


class TopicService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.topics = TopicRepository(db)

    def list_topics(self, user: User | None) -> list[TopicResponse]:
        followed = (
            {topic.id: followed_at for topic, followed_at in self.topics.user_topics(user.id)}
            if user is not None
            else {}
        )
        return [
            topic_to_response(topic, followed_at=followed.get(topic.id))
            for topic in self.topics.list_all()
        ]

    def user_topics(self, user: User) -> list[TopicResponse]:
        return [
            topic_to_response(topic, followed_at=followed_at)
            for topic, followed_at in self.topics.user_topics(user.id)
        ]

    def replace(self, payload: TopicPreferencesRequest, user: User) -> list[TopicResponse]:
        selected, missing = self.topics.resolve(
            topic_ids=payload.topic_ids or [],
            topic_slugs=[slug.strip() for slug in (payload.topic_slugs or []) if slug.strip()],
        )
        if missing:
            raise ValidationAppError(
                "Unknown topics: " + ", ".join(sorted(missing)),
                code="UNKNOWN_TOPICS",
                details=[
                    {"field": "topicSlugs", "message": f"Unknown topic '{value}'."}
                    for value in missing
                ],
            )

        self.topics.replace_for_user(user.id, [topic.id for topic in selected])
        self.db.commit()
        return self.user_topics(user)

    def follow(self, topic_id: uuid.UUID, user: User) -> tuple[uuid.UUID, bool, int]:
        topic = self.topics.get_by_id(topic_id)
        if topic is None:
            raise NotFoundError("Topic not found")
        self.topics.follow(user.id, topic.id)
        self.db.commit()
        return topic.id, True, self.topics.count_for_user(user.id)

    def unfollow(self, topic_id: uuid.UUID, user: User) -> tuple[uuid.UUID, bool, int]:
        topic = self.topics.get_by_id(topic_id)
        if topic is None:
            raise NotFoundError("Topic not found")
        self.topics.unfollow(user.id, topic.id)
        self.db.commit()
        return topic.id, False, self.topics.count_for_user(user.id)
