"""Deterministic, explainable article recommendations.

The algorithm is intentionally simple and reproducible:

1. Gather the reader's signals from the existing tables (followed topics,
   followed authors, likes, bookmarks and reading history).
2. Score every published article in a bounded pool.
3. Sort by score, then by publication date, and paginate.

Guests (and signed-in readers who have not produced any signal yet) receive a
popularity/freshness fallback instead of an empty page. There are no embeddings,
no vector database and no random component, so the same reader always gets the
same ranking for unchanged data.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.article import Article
from app.models.user import User
from app.repositories.article_repository import ArticleRepository
from app.repositories.bookmark_repository import BookmarkRepository
from app.repositories.follow_repository import FollowRepository
from app.repositories.like_repository import LikeRepository
from app.repositories.reading_history_repository import ReadingHistoryRepository
from app.repositories.topic_repository import TopicRepository
from app.schemas.recommendation import (
    RecommendationListResponse,
    RecommendationSignals,
    RecommendedArticle,
)
from app.services.serializers import article_to_response

#: How many newest published articles are scored per request.
POOL_LIMIT = 400
#: How many rows of each reader signal are read.
SIGNAL_LIMIT = 100

TOPIC_CATEGORY_WEIGHT = 8.0
TOPIC_TAG_WEIGHT = 3.0
FOLLOWED_AUTHOR_WEIGHT = 10.0
CATEGORY_AFFINITY_WEIGHT = 4.0
TAG_AFFINITY_WEIGHT = 2.0
RECENCY_WEIGHT = 2.0
READ_PENALTY = 6.0
ENGAGEMENT_BONUS = 0.5
MAX_REASONS = 3


def _normalise(value: str) -> str:
    return (value or "").strip().lower().replace("-", " ")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class _ReaderProfile:
    followed_topic_slugs: set[str] = field(default_factory=set)
    followed_topic_terms: set[str] = field(default_factory=set)
    topic_labels: dict[str, str] = field(default_factory=dict)
    followed_author_ids: set[object] = field(default_factory=set)
    liked_ids: set[object] = field(default_factory=set)
    bookmarked_ids: set[object] = field(default_factory=set)
    read_ids: set[object] = field(default_factory=set)
    affinity_categories: dict[str, str] = field(default_factory=dict)
    affinity_tags: dict[str, str] = field(default_factory=dict)
    counts: dict[str, int] = field(default_factory=dict)

    @property
    def has_signal(self) -> bool:
        return any(
            (
                self.followed_topic_slugs,
                self.followed_author_ids,
                self.liked_ids,
                self.bookmarked_ids,
                self.read_ids,
            )
        )


class RecommendationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.articles = ArticleRepository(db)
        self.topics = TopicRepository(db)
        self.follows = FollowRepository(db)
        self.likes = LikeRepository(db)
        self.bookmarks = BookmarkRepository(db)
        self.history = ReadingHistoryRepository(db)

    # ------------------------------------------------------------------ public
    def recommend(
        self,
        user: User | None,
        *,
        page: int,
        page_size: int,
    ) -> RecommendationListResponse:
        profile = self._build_profile(user)
        pool = self.articles.recommendation_pool(limit=POOL_LIMIT)

        scored = [
            self._score(article, profile, personalised=profile.has_signal)
            for article in pool
        ]
        # The pool is already newest-first; a stable sort by score therefore
        # breaks ties by publication date without re-parsing timestamps.
        scored.sort(key=lambda item: -item.score)

        total = len(scored)
        start = (page - 1) * page_size
        items = scored[start : start + page_size]

        return RecommendationListResponse(
            items=[
                RecommendedArticle(
                    article=item.article,
                    score=item.score,
                    reasons=item.reasons,
                    reason_codes=item.reason_codes,
                )
                for item in items
            ],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=(total + page_size - 1) // page_size if total else 0,
            personalized=profile.has_signal,
            signals=RecommendationSignals(
                followed_topics=profile.counts.get("topics", 0),
                followed_authors=profile.counts.get("authors", 0),
                liked_articles=profile.counts.get("likes", 0),
                bookmarked_articles=profile.counts.get("bookmarks", 0),
                read_articles=profile.counts.get("reads", 0),
                personalized=profile.has_signal,
            ),
        )

    # ----------------------------------------------------------------- profile
    def _build_profile(self, user: User | None) -> _ReaderProfile:
        profile = _ReaderProfile()
        if user is None:
            return profile

        followed_topics = self.topics.user_topics(user.id)
        for topic, _followed_at in followed_topics:
            profile.followed_topic_slugs.add(topic.slug)
            profile.followed_topic_terms.add(_normalise(topic.slug))
            profile.followed_topic_terms.add(_normalise(topic.name))
            profile.topic_labels[topic.slug] = topic.name
            profile.topic_labels[_normalise(topic.name)] = topic.name

        followed_authors = self.follows.followed_authors(user.id)
        profile.followed_author_ids = {author.id for author, _ in followed_authors}

        liked, _ = self.likes.list_articles(
            user.id, page=1, page_size=SIGNAL_LIMIT, sort="recent"
        )
        bookmarked, _ = self.bookmarks.list_articles(
            user.id, page=1, page_size=SIGNAL_LIMIT, sort="recent"
        )
        history, _ = self.history.list_entries(
            user.id, page=1, page_size=SIGNAL_LIMIT, sort="recent"
        )

        for article in liked:
            profile.liked_ids.add(article.id)
            self._add_category(profile.affinity_categories, article, "liked")
            self._add_tags(profile.affinity_tags, article)

        for article in bookmarked:
            profile.bookmarked_ids.add(article.id)
            self._add_category(profile.affinity_categories, article, "saved")
            self._add_tags(profile.affinity_tags, article)

        for _entry, article in history:
            profile.read_ids.add(article.id)
            self._add_category(profile.affinity_categories, article, "read")

        profile.counts = {
            "topics": len(followed_topics),
            "authors": len(followed_authors),
            "likes": self.likes.count_for_user(user.id),
            "bookmarks": self.bookmarks.count_for_user(user.id),
            "reads": self.history.count_for_user(user.id),
        }
        return profile

    @staticmethod
    def _add_category(target: dict[str, str], article: Article, source: str) -> None:
        if article.category is not None:
            target.setdefault(article.category.slug, source)

    @staticmethod
    def _add_tags(target: dict[str, str], article: Article) -> None:
        for tag in article.tags:
            target.setdefault(tag.slug, tag.name)
            target.setdefault(_normalise(tag.name), tag.name)

    # ----------------------------------------------------------------- scoring
    def _score(
        self, article: Article, profile: _ReaderProfile, *, personalised: bool
    ) -> RecommendedArticle:
        score = 0.0
        reasons: list[str] = []
        codes: list[str] = []

        def add(points: float, reason: str | None, code: str) -> None:
            nonlocal score
            score += points
            if reason and reason not in reasons:
                reasons.append(reason)
            if code not in codes:
                codes.append(code)

        if personalised:
            self._score_topics(article, profile, add)
            if article.author_id in profile.followed_author_ids:
                add(FOLLOWED_AUTHOR_WEIGHT, "From an author you follow", "followed_author")
            self._score_affinity(article, profile, add)
            if article.id in profile.read_ids:
                score -= READ_PENALTY
                codes.append("already_read")
            if article.id in profile.liked_ids or article.id in profile.bookmarked_ids:
                add(ENGAGEMENT_BONUS, None, "known_article")

        self._score_popularity_and_recency(article, add, personalised=personalised)

        if not reasons:
            reasons.append("Selected from the latest published work")

        # Round so the contract is stable across processes and databases.
        return RecommendedArticle(
            article=article_to_response(article),
            score=round(max(score, 0.0), 2),
            reasons=reasons[:MAX_REASONS],
            reason_codes=codes,
        )

    @staticmethod
    def _score_topics(article: Article, profile: _ReaderProfile, add) -> None:
        category_slug = article.category.slug if article.category else ""
        category_term = _normalise(category_slug)
        category_match = (
            category_slug in profile.followed_topic_slugs
            or category_term in profile.followed_topic_terms
        )
        if category_match:
            label = profile.topic_labels.get(category_slug) or profile.topic_labels.get(
                category_term
            )
            add(
                TOPIC_CATEGORY_WEIGHT,
                f"Matches your topic: {label}" if label else "Matches a topic you follow",
                "followed_topic",
            )

        matched_tags: list[str] = []
        for tag in article.tags:
            if (
                tag.slug in profile.followed_topic_slugs
                or _normalise(tag.slug) in profile.followed_topic_terms
                or _normalise(tag.name) in profile.followed_topic_terms
            ):
                matched_tags.append(tag.name)
        for tag_name in matched_tags[:2]:
            add(
                TOPIC_TAG_WEIGHT,
                f"Covers a topic you follow: {tag_name}",
                "followed_topic_tag",
            )

    @staticmethod
    def _score_affinity(article: Article, profile: _ReaderProfile, add) -> None:
        category_slug = article.category.slug if article.category else ""
        source = profile.affinity_categories.get(category_slug)
        if source:
            label = article.category.name if article.category else category_slug
            reason = {
                "read": f"Because you read {label}",
                "liked": f"Similar to {label} articles you liked",
                "saved": f"Similar to {label} articles you saved",
            }.get(source, f"More from {label}")
            add(CATEGORY_AFFINITY_WEIGHT, reason, "category_affinity")

        for tag in article.tags:
            if tag.slug in profile.affinity_tags or _normalise(tag.name) in profile.affinity_tags:
                add(
                    TAG_AFFINITY_WEIGHT,
                    f"Because you engage with {tag.name}",
                    "tag_affinity",
                )
                break

    @staticmethod
    def _score_popularity_and_recency(article: Article, add, *, personalised: bool) -> None:
        popularity = min(3.0, article.views_count / 5000 + article.likes_count / 50)
        if popularity > 0:
            add(popularity, None, "popularity")

        if article.published_at is not None:
            published = article.published_at
            if published.tzinfo is None:
                published = published.replace(tzinfo=timezone.utc)
            age_days = (_utcnow() - published).total_seconds() / 86400
            if age_days <= 14:
                add(
                    RECENCY_WEIGHT,
                    "Recently published" if not personalised else None,
                    "recent",
                )
            elif age_days <= 30:
                add(1.0, None, "recent")
