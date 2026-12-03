"""Hybrid deterministic and semantic article recommendations.

The algorithm is intentionally simple and reproducible:

1. Gather the reader's signals from the existing tables (followed topics,
   followed authors, likes, bookmarks and reading history).
2. Score every published article in a bounded pool.
3. Blend BGE-M3 similarity with the existing explainable signals.
4. Sort by score, then by publication date, and paginate.

Guests (and signed-in readers who have not produced any signal yet) receive a
popularity/freshness fallback instead of an empty page. Missing embeddings leave
the deterministic scoring path unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import logging
import math

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.article import Article
from app.models.user import User
from app.repositories.article_repository import ArticleRepository
from app.repositories.article_embedding_repository import ArticleEmbeddingRepository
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

logger = logging.getLogger("techblog.recommendations")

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
SEMANTIC_WEIGHT = 10.0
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
    semantic_vector: list[float] | None = None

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
        self.embeddings = ArticleEmbeddingRepository(db)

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
        semantic_scores: dict[object, float] = {}
        if profile.semantic_vector is not None:
            try:
                semantic_scores = self.embeddings.semantic_scores(
                    {article.id for article in pool},
                    profile.semantic_vector,
                    model_name=get_settings().embedding_model,
                )
            except Exception:
                self.db.rollback()
                logger.exception("semantic recommendation retrieval failed")

        scored = [
            self._score(
                article,
                profile,
                personalised=profile.has_signal,
                semantic_score=semantic_scores.get(article.id, 0.0),
            )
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

    def related(self, article: Article, *, limit: int = 6) -> list[RecommendedArticle]:
        settings = get_settings()
        scores: dict[object, float] = {}
        try:
            vectors = self.embeddings.for_articles(
                {article.id}, model_name=settings.embedding_model
            )
            if vectors and self.embeddings.is_postgres:
                vector = [
                    sum(row.embedding[index] for row in vectors) / len(vectors)
                    for index in range(settings.embedding_dimension)
                ]
                norm = math.sqrt(sum(value * value for value in vector))
                if norm:
                    pool = self.articles.recommendation_pool(limit=POOL_LIMIT)
                    scores = self.embeddings.semantic_scores(
                        {item.id for item in pool if item.id != article.id},
                        [value / norm for value in vector],
                        model_name=settings.embedding_model,
                    )
        except Exception:
            # Semantic retrieval is an enhancement: never let it break the page.
            self.db.rollback()
            logger.warning(
                "related-article semantic retrieval unavailable; using the "
                "deterministic fallback",
                exc_info=True,
            )
            scores = {}

        candidates = [
            item
            for item in self.articles.recommendation_pool(limit=POOL_LIMIT)
            if item.id != article.id
        ]
        if scores:
            candidates.sort(key=lambda item: scores.get(item.id, 0.0), reverse=True)
        else:
            category_id = article.category_id
            candidates.sort(
                key=lambda item: (
                    item.category_id == category_id,
                    item.likes_count + item.views_count,
                    item.published_at or item.created_at,
                ),
                reverse=True,
            )
        result: list[RecommendedArticle] = []
        seen: set[object] = set()
        for item in candidates:
            if item.id in seen:
                continue
            seen.add(item.id)
            similarity = scores.get(item.id, 0.0)
            category_match = item.category_id == article.category_id
            result.append(
                RecommendedArticle(
                    article=article_to_response(item),
                    score=round(similarity * SEMANTIC_WEIGHT, 2),
                    reasons=[
                        "Semantically similar to this article"
                        if similarity > 0
                        else "More from this category"
                        if category_match
                        else "Popular recent article"
                    ],
                    reason_codes=[
                        "semantic_similarity"
                        if similarity > 0
                        else "category_fallback"
                        if category_match
                        else "popularity_fallback"
                    ],
                )
            )
            if len(result) >= limit:
                break
        return result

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
        profile.semantic_vector = self._interest_vector(profile)
        return profile

    def _interest_vector(self, profile: _ReaderProfile) -> list[float] | None:
        weights: dict[object, float] = {}
        for article_id in profile.liked_ids:
            weights[article_id] = max(weights.get(article_id, 0.0), 3.0)
        for article_id in profile.bookmarked_ids:
            weights[article_id] = max(weights.get(article_id, 0.0), 4.0)
        for article_id in profile.read_ids:
            weights[article_id] = max(weights.get(article_id, 0.0), 2.0)
        if not weights:
            return None

        try:
            rows = self.embeddings.for_articles(
                set(weights), model_name=get_settings().embedding_model
            )
        except Exception:
            self.db.rollback()
            logger.warning(
                "could not load reader article embeddings; falling back to "
                "deterministic signals",
                exc_info=True,
            )
            return None
        by_article: dict[object, list[list[float]]] = {}
        for row in rows:
            by_article.setdefault(row.article_id, []).append(row.embedding)
        dimension = get_settings().embedding_dimension
        total = [0.0] * dimension
        total_weight = 0.0
        for article_id, vectors in by_article.items():
            weight = weights[article_id]
            article_vector = [
                sum(vector[index] for vector in vectors) / len(vectors)
                for index in range(dimension)
            ]
            for index, value in enumerate(article_vector):
                total[index] += value * weight
            total_weight += weight
        norm = math.sqrt(sum(value * value for value in total))
        if total_weight == 0 or norm == 0:
            return None
        return [value / norm for value in total]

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
        self,
        article: Article,
        profile: _ReaderProfile,
        *,
        personalised: bool,
        semantic_score: float = 0.0,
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
            if semantic_score > 0:
                add(
                    SEMANTIC_WEIGHT * semantic_score,
                    "Similar to articles you engaged with",
                    "semantic_similarity",
                )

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
