"""Reader dashboard: a live summary of the caller's reading activity."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.dependencies import CurrentUser, ReaderServiceDep
from app.api.v1.endpoints.docs import AUTH_REQUIRED
from app.schemas.dashboard import DashboardResponse

router = APIRouter(tags=["User Dashboard"])


@router.get(
    "/users/me/dashboard",
    response_model=DashboardResponse,
    summary="Get my reader dashboard",
    description=(
        "Everything the reader dashboard needs in one response.\n\n"
        "**Counts** are live `COUNT(*)` queries over the caller's own rows "
        "(bookmarks, likes, reading history, completed articles, followed "
        "authors and topics) — never estimated or cached client values.\n\n"
        "**Embedded lists** are capped (4 recent reads, 4 recent bookmarks, 10 "
        "followed authors, all followed topics) and fetched with a fixed number "
        "of queries, including batched author statistics, so there is no N+1.\n\n"
        "The user id always comes from the session; this endpoint accepts no "
        "user parameter, so one reader cannot request another's dashboard."
    ),
    responses={
        200: {
            "description": "The caller's dashboard summary.",
            "content": {
                "application/json": {
                    "example": {
                        "user": {
                            "id": "f1a2b3c4-d5e6-4f70-8a9b-0c1d2e3f4a5b",
                            "name": "Sameen Shaw",
                            "email": "sameen@aetherjournal.dev",
                        },
                        "stats": {
                            "bookmarksCount": 12,
                            "likedArticlesCount": 8,
                            "articlesReadCount": 15,
                            "completedArticlesCount": 9,
                            "followedAuthorsCount": 4,
                            "followedTopicsCount": 5,
                        },
                        "recentlyRead": [],
                        "recentBookmarks": [],
                        "followedAuthors": [],
                        "followedTopics": [],
                    }
                }
            },
        },
        401: AUTH_REQUIRED,
    },
)
def get_my_dashboard(
    current_user: CurrentUser,
    reader_service: ReaderServiceDep,
) -> DashboardResponse:
    return reader_service.dashboard(current_user)
