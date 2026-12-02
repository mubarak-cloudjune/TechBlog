"""Personalised recommendation feed.

The endpoint is anonymous-friendly: guests get a popularity/freshness fallback
instead of a 401, which matches the reader-facing `/recommended` page. Signed-in
callers are always identified from their session; no user id is accepted from
the client.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.dependencies import OptionalUser, RecommendationServiceDep
from app.api.v1.endpoints.common import PAGE, PAGE_SIZE
from app.api.v1.endpoints.docs import VALIDATION
from app.schemas.recommendation import RecommendationListResponse

router = APIRouter(tags=["Recommendations"])


@router.get(
    "/users/me/recommendations",
    response_model=RecommendationListResponse,
    summary="Get recommended articles",
    description=(
        "A deterministic, explainable feed built from followed topics, followed "
        "authors, likes, bookmarks and reading history.\n\n"
        "**Personalised** results include a `reasons` chip per article and a "
        "live `signals` summary. **Guests** (or a new account with no signals) "
        "receive a popularity/freshness fallback with `personalized: false`.\n\n"
        "Only published articles are ever returned. Scoring is capped to a "
        "bounded newest-first pool, so the response time stays predictable."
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
