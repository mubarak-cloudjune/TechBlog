"""Reader interactions: bookmarks, likes, reading history and the dashboard.

Ownership is never taken from the request: the user is always the authenticated
caller. Every write is scoped to that user id, so one reader can neither see nor
delete another reader's records.

Counters
--------
`articles.likes_count` is recomputed from the `likes` table inside the same
transaction as a like/unlike, after locking the article row. It is never
accepted from a client.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.core.permissions import is_editorial, owns_article
from app.models.article import Article, ArticleStatus
from app.models.author import Author
from app.models.reading_history import ReadingHistory
from app.models.user import User
from app.repositories.article_repository import ArticleRepository
from app.repositories.author_repository import AuthorRepository
from app.repositories.bookmark_repository import BookmarkRepository
from app.repositories.follow_repository import FollowRepository
from app.repositories.like_repository import LikeRepository
from app.repositories.reading_history_repository import ReadingHistoryRepository
from app.repositories.topic_repository import TopicRepository
from app.schemas.dashboard import (
    DashboardResponse,
    DashboardStats,
    DashboardUser,
)
from app.schemas.reading_history import ReadingProgressRequest
from app.services.serializers import (
    article_to_response,
    author_to_response,
    reading_history_to_response,
    topic_to_response,
)

#: How many items each embedded dashboard list carries.
DASHBOARD_RECENT_LIMIT = 4
DASHBOARD_FOLLOWED_AUTHORS_LIMIT = 10


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ReaderService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.articles = ArticleRepository(db)
        self.authors = AuthorRepository(db)
        self.bookmarks = BookmarkRepository(db)
        self.likes = LikeRepository(db)
        self.history = ReadingHistoryRepository(db)
        self.follows = FollowRepository(db)
        self.topics = TopicRepository(db)

    # -------------------------------------------------------------- helpers
    def _visibility(self, user: User) -> list[object]:
        """SQL conditions limiting a joined `Article` to what `user` may read.

        Published articles are always visible; an author also sees their own
        unpublished work, and editors/admins see everything.
        """
        if is_editorial(user):
            return []
        return [
            or_(
                Article.status == ArticleStatus.PUBLISHED.value,
                Article.author_id.in_(
                    select(Author.id).where(Author.user_id == user.id)
                ),
            )
        ]

    @staticmethod
    def _visible(article: Article, user: User) -> bool:
        return (
            article.status == ArticleStatus.PUBLISHED.value
            or is_editorial(user)
            or owns_article(article, user)
        )

    def _article_or_404(self, article_id: uuid.UUID) -> Article:
        article = self.articles.get_by_id(article_id)
        if article is None:
            raise NotFoundError("Article not found")
        return article

    def visible_article(self, article_id: uuid.UUID, user: User) -> Article:
        article = self._article_or_404(article_id)
        if not self._visible(article, user):
            raise NotFoundError("Article not found")
        return article

    # ------------------------------------------------------------ bookmarks
    def bookmark(self, article_id: uuid.UUID, user: User) -> uuid.UUID:
        article = self.visible_article(article_id, user)
        self.bookmarks.add(user.id, article.id)
        self.db.commit()
        return article.id

    def remove_bookmark(self, article_id: uuid.UUID, user: User) -> uuid.UUID:
        # Removal is deliberately allowed for articles that later became
        # inaccessible, so a reader can always clean up their own shelf.
        article = self._article_or_404(article_id)
        self.bookmarks.remove(user.id, article.id)
        self.db.commit()
        return article.id

    def list_bookmarks(
        self, user: User, *, page: int, page_size: int, sort: str = "recent"
    ) -> tuple[list[Article], int]:
        return self.bookmarks.list_articles(
            user.id,
            page=page,
            page_size=page_size,
            sort="oldest" if sort == "oldest" else "recent",
            visibility=self._visibility(user),
        )

    # ---------------------------------------------------------------- likes
    def like(self, article_id: uuid.UUID, user: User) -> tuple[uuid.UUID, bool, int]:
        self.visible_article(article_id, user)
        # Lock the row first: concurrent likes then serialise, and each recounts
        # the table after the other transaction has committed.
        article = self.articles.lock_by_id(article_id)
        if article is None:  # pragma: no cover - deleted between the two reads
            raise NotFoundError("Article not found")
        self.likes.add(user.id, article.id)
        count = self.likes.recount(article)
        self.db.commit()
        return article.id, True, count

    def unlike(self, article_id: uuid.UUID, user: User) -> tuple[uuid.UUID, bool, int]:
        article = self._article_or_404(article_id)
        locked = self.articles.lock_by_id(article.id)
        if locked is None:  # pragma: no cover - deleted between the two reads
            raise NotFoundError("Article not found")
        self.likes.remove(user.id, locked.id)
        count = self.likes.recount(locked)
        self.db.commit()
        return locked.id, False, count

    def like_status(
        self, article_id: uuid.UUID, user: User | None
    ) -> tuple[uuid.UUID, bool, int]:
        article = self._article_or_404(article_id)
        if user is None:
            if article.status != ArticleStatus.PUBLISHED.value:
                raise NotFoundError("Article not found")
            return article.id, False, article.likes_count
        if not self._visible(article, user):
            raise NotFoundError("Article not found")
        return article.id, self.likes.exists(user.id, article.id), article.likes_count

    def list_liked(
        self, user: User, *, page: int, page_size: int, sort: str = "recent"
    ) -> tuple[list[Article], int]:
        return self.likes.list_articles(
            user.id,
            page=page,
            page_size=page_size,
            sort="oldest" if sort == "oldest" else "recent",
            visibility=self._visibility(user),
        )

    # ------------------------------------------------------ reading history
    def record_progress(
        self, article_id: uuid.UUID, payload: ReadingProgressRequest, user: User
    ) -> tuple[Article, "ReadingHistory"]:
        article = self.visible_article(article_id, user)
        entry = self.history.upsert(
            user_id=user.id,
            article_id=article.id,
            progress_percent=payload.progress_percent,
            completed=payload.completed,
            now=_utcnow(),
        )
        self.db.commit()
        return article, entry

    def list_history(
        self, user: User, *, page: int, page_size: int, sort: str = "recent"
    ):
        return self.history.list_entries(
            user.id,
            page=page,
            page_size=page_size,
            sort="oldest" if sort == "oldest" else "recent",
            visibility=self._visibility(user),
        )

    def clear_history(self, user: User) -> int:
        deleted = self.history.clear(user.id)
        self.db.commit()
        return deleted

    # ------------------------------------------------------------ dashboard
    def dashboard(self, user: User) -> DashboardResponse:
        visibility = self._visibility(user)

        recently_read = [
            reading_history_to_response(entry, article)
            for entry, article in self.history.recent_entries(
                user.id, limit=DASHBOARD_RECENT_LIMIT, visibility=visibility
            )
        ]
        recent_bookmarks = [
            article_to_response(article)
            for article in self.bookmarks.recent_articles(
                user.id, limit=DASHBOARD_RECENT_LIMIT, visibility=visibility
            )
        ]

        followed = self.follows.followed_authors(user.id)[
            :DASHBOARD_FOLLOWED_AUTHORS_LIMIT
        ]
        stats_by_author = self.authors.stats_for([author.id for author, _ in followed])
        followed_authors = []
        for author, _followed_at in followed:
            articles_count, total_reads, followers_count = stats_by_author.get(
                author.id, (0, 0, 0)
            )
            followed_authors.append(
                author_to_response(
                    author,
                    articles_count=articles_count,
                    total_reads=total_reads,
                    followers_count=followers_count,
                )
            )

        followed_topics = [
            topic_to_response(topic, followed_at=followed_at)
            for topic, followed_at in self.topics.user_topics(user.id)
        ]

        return DashboardResponse(
            user=DashboardUser(id=user.id, name=user.name, email=user.email),
            stats=DashboardStats(
                bookmarks_count=self.bookmarks.count_for_user(user.id),
                liked_articles_count=self.likes.count_for_user(user.id),
                articles_read_count=self.history.count_for_user(user.id),
                completed_articles_count=self.history.completed_count(user.id),
                followed_authors_count=self.follows.count_for_user(user.id),
                followed_topics_count=self.topics.count_for_user(user.id),
            ),
            recently_read=recently_read,
            recent_bookmarks=recent_bookmarks,
            followed_authors=followed_authors,
            followed_topics=followed_topics,
        )
