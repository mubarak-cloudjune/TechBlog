"""Queries for article section vectors."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models.article import Article, ArticleStatus
from app.models.article_embedding import ArticleEmbedding


def vector_storage_available(db: Session) -> bool:
    """Return True only when the pgvector-backed embeddings table exists.

    Deployments without the pgvector extension still serve every deterministic
    feature; they simply skip semantic retrieval instead of raising a 500.
    """
    bind = db.get_bind()
    if bind is None or bind.dialect.name != "postgresql":
        return False
    try:
        return (
            db.execute(text("SELECT to_regclass('public.article_embeddings')")).scalar()
            is not None
        )
    except Exception:  # pragma: no cover - defensive for broken connections
        db.rollback()
        return False


class ArticleEmbeddingRepository:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.is_postgres = db.get_bind().dialect.name == "postgresql"

    def for_articles(
        self, article_ids: set[uuid.UUID], *, model_name: str
    ) -> list[ArticleEmbedding]:
        if not article_ids or not vector_storage_available(self.db):
            return []
        return list(
            self.db.scalars(
                select(ArticleEmbedding).where(
                    ArticleEmbedding.article_id.in_(article_ids),
                    ArticleEmbedding.model_name == model_name,
                )
            )
        )

    def semantic_scores(
        self,
        article_ids: set[uuid.UUID],
        vector: list[float],
        *,
        model_name: str,
    ) -> dict[uuid.UUID, float]:
        if (
            not article_ids
            or not self.is_postgres
            or not vector_storage_available(self.db)
        ):
            return {}
        distance = ArticleEmbedding.embedding.cosine_distance(vector)
        rows = self.db.execute(
            select(ArticleEmbedding.article_id, func.min(distance))
            .join(Article, Article.id == ArticleEmbedding.article_id)
            .where(
                ArticleEmbedding.model_name == model_name,
                ArticleEmbedding.article_id.in_(article_ids),
                Article.status == ArticleStatus.PUBLISHED.value,
            )
            .group_by(ArticleEmbedding.article_id)
        ).all()
        return {
            article_id: max(0.0, min(1.0, 1.0 - float(distance_value)))
            for article_id, distance_value in rows
        }

    def nearest_for_article(
        self,
        article_id: uuid.UUID,
        vector: list[float],
        *,
        model_name: str,
        limit: int,
    ) -> list[tuple[uuid.UUID, float]]:
        if not self.is_postgres or not vector_storage_available(self.db):
            return []
        distance = ArticleEmbedding.embedding.cosine_distance(vector)
        rows = self.db.execute(
            select(ArticleEmbedding.article_id, distance)
            .join(Article, Article.id == ArticleEmbedding.article_id)
            .where(
                ArticleEmbedding.article_id != article_id,
                ArticleEmbedding.model_name == model_name,
                Article.status == ArticleStatus.PUBLISHED.value,
            )
            .order_by(distance)
            .limit(limit * 8)
        ).all()
        scores: dict[uuid.UUID, float] = {}
        for candidate_id, distance_value in rows:
            similarity = max(0.0, min(1.0, 1.0 - float(distance_value)))
            scores[candidate_id] = max(scores.get(candidate_id, 0.0), similarity)
        return sorted(scores.items(), key=lambda item: item[1], reverse=True)[:limit]
