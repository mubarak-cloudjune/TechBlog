"""Personalised recommendation feed.

The endpoint is anonymous-friendly: guests get a popularity/freshness fallback
instead of a 401, which matches the reader-facing `/recommended` page. Signed-in
callers are always identified from their session; no user id is accepted from
the client.
"""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import func, select

from app.api.dependencies import ArticleServiceDep, OptionalUser, RecommendationServiceDep
from app.api.v1.endpoints.common import PAGE, PAGE_SIZE
from app.api.v1.endpoints.docs import VALIDATION
from app.core.exceptions import NotFoundError
from app.models.article import ArticleStatus
from app.models.article_embedding import ArticleEmbedding
from app.schemas.recommendation import RecommendationListResponse, RecommendedArticle
from app.services.serializers import article_to_response

router = APIRouter(tags=["Recommendations"])


@router.get(
    "/users/me/recommendations",
    response_model=RecommendationListResponse,
    summary="Get recommended articles",
    description=(
        "An explainable feed combining followed topics, followed authors, likes, "
        "bookmarks and reading history with local BGE-M3 semantic similarity when "
        "article vectors are available.\n\n"
        "**Personalised** results include a `reasons` chip per article and a "
        "live `signals` summary. **Guests** (or a new account with no signals) "
        "receive a popularity/freshness fallback with `personalized: false`.\n\n"
        "Only published articles are ever returned. Scoring is capped to a "
        "bounded newest-first pool; missing vectors use the deterministic "
        "behavioral scoring path."
    ),
    responses={
        200: {"description": "A page of scored, explained recommendations."},
        422: VALIDATION,
    },
)
def list_recommendations(
    recommendation_service: RecommendationServiceDep,
    current_user: OptionalUser,
    page: PAGE = 1,
    page_size: PAGE_SIZE = 12,
) -> RecommendationListResponse:
    return recommendation_service.recommend(
        current_user,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/articles/{slug}/related",
    response_model=list[RecommendedArticle],
    summary="Get similar published articles",
    responses={404: {"description": "Article not found."}},
)
def list_related_articles(
    slug: str,
    article_service: ArticleServiceDep,
    recommendation_service: RecommendationServiceDep,
    current_user: OptionalUser,
) -> list[RecommendedArticle]:
    article = article_service.get_by_slug(slug, current_user)
    if article.status != ArticleStatus.PUBLISHED.value:
        raise NotFoundError("Article not found")
    return recommendation_service.related(article)
