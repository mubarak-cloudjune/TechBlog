"""Author following.

`followersCount` on the author API is derived from these records. Following is
idempotent: a repeated POST or DELETE returns the current state instead of an
error, which keeps optimistic UI retries safe.
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.user import User
from app.repositories.author_repository import AuthorRepository
from app.repositories.follow_repository import FollowRepository
from app.schemas.author import AuthorResponse
from app.services.serializers import author_to_response


class FollowService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.authors = AuthorRepository(db)
        self.follows = FollowRepository(db)

    def _author_or_404(self, author_id: uuid.UUID):
        author = self.authors.get_by_id(author_id)
        if author is None:
            raise NotFoundError("Author not found")
        return author

    def follow(self, author_id: uuid.UUID, user: User) -> tuple[uuid.UUID, bool, int]:
        author = self._author_or_404(author_id)
        self.follows.follow(user.id, author.id)
        self.db.commit()
        return author.id, True, self.follows.followers_count(author.id)

    def unfollow(self, author_id: uuid.UUID, user: User) -> tuple[uuid.UUID, bool, int]:
        author = self._author_or_404(author_id)
        self.follows.unfollow(user.id, author.id)
        self.db.commit()
        return author.id, False, self.follows.followers_count(author.id)

    def status(self, author_id: uuid.UUID, user: User | None) -> tuple[uuid.UUID, bool, int]:
        author = self._author_or_404(author_id)
        following = (
            self.follows.is_following(user.id, author.id) if user is not None else False
        )
        return author.id, following, self.follows.followers_count(author.id)

    def followed_authors(self, user: User) -> list[AuthorResponse]:
        followed = self.follows.followed_authors(user.id)
        stats = self.authors.stats_for([author.id for author, _ in followed])
        responses: list[AuthorResponse] = []
        for author, _followed_at in followed:
            articles_count, total_reads, followers_count = stats.get(
                author.id, (0, 0, 0)
            )
            responses.append(
                author_to_response(
                    author,
                    articles_count=articles_count,
                    total_reads=total_reads,
                    followers_count=followers_count,
                )
            )
        return responses
