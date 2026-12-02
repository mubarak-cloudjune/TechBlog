"""Recommendation contracts.

Recommendations are deterministic, explainable and built only from signals the
reader already produced (followed topics, followed authors, likes, bookmarks and
reading history). No embeddings, vector store or opaque model is involved, so
every score can be reproduced from the database.
"""

from __future__ import annotations

from pydantic import Field

from app.schemas.article import ArticleResponse
from app.schemas.base import CamelModel


class RecommendationSignals(CamelModel):
    """How much signal the caller actually had (all counts are live)."""

    followed_topics: int = Field(..., ge=0)
    followed_authors: int = Field(..., ge=0)
    liked_articles: int = Field(..., ge=0)
    bookmarked_articles: int = Field(..., ge=0)
    read_articles: int = Field(..., ge=0)
    personalized: bool = Field(
        ...,
        description="False for guests or a signed-in reader with no signals yet.",
    )


class RecommendedArticle(CamelModel):
    article: ArticleResponse
    score: float = Field(..., description="Deterministic relevance score.")
    reasons: list[str] = Field(
        default_factory=list,
        description="Human-readable explanations the UI can show as chips.",
    )
    reason_codes: list[str] = Field(
        default_factory=list,
        description="Stable machine-readable codes for analytics and tests.",
    )


class RecommendationListResponse(CamelModel):
    items: list[RecommendedArticle]
    total: int
    page: int
    page_size: int
    total_pages: int
    personalized: bool
    signals: RecommendationSignals
