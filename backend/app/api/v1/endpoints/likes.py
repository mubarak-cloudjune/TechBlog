"""Like endpoints.

The article's own `likesCount` is the single public number. `GET
/articles/{id}/like-status` is anonymous-friendly (returning the public count)
but only reveals `liked` to the authenticated owner of the like.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.dependencies import (
    CurrentUser,
    OptionalUser,
    ReaderServiceDep,
)
from app.api.v1.endpoints.common import PAGE, PAGE_SIZE, article_page
from app.api.v1.endpoints.docs import AUTH_REQUIRED, NOT_FOUND, VALIDATION
from app.schemas.article import ArticleListResponse
from app.schemas.like import LikeResponse, LikeStatusResponse

router = APIRouter(tags=["Likes"])


@router.post(
    "/articles/{article_id}/like",
    response_model=LikeResponse,
    summary="Like an article",
    description=(
        "Adds the caller's like and returns the recomputed total.\n\n"
        "`articles.likesCount` is never accepted from a client: the server "
        "locks the article row, inserts the like, recounts the `likes` table and "
        "writes that number in one transaction, so concurrent likes cannot drift "
        "the counter. Liking twice is a no-op that returns the current state."
    ),
    responses={
        200: {
            "description": "The caller's like state and the authoritative count.",
            "content": {
                "application/json": {
                    "example": {
                        "articleId": "6f1c2f4a-5b1a-4a0e-9d31-8b1b0f3c9a10",
                        "liked": True,
                        "likesCount": 313,
                    }
                }
            },
        },
        401: AUTH_REQUIRED,
        404: NOT_FOUND,
        422: VALIDATION,
    },
)
def like_article(
    article_id: uuid.UUID,
    current_user: CurrentUser,
    reader_service: ReaderServiceDep,
) -> LikeResponse:
    liked_id, liked, count = reader_service.like(article_id, current_user)
    return LikeResponse(article_id=liked_id, liked=liked, likes_count=count)


@router.delete(
    "/articles/{article_id}/like",
    response_model=LikeResponse,
    summary="Unlike an article",
    description=(
        "Removes **only the caller's** like and returns the recomputed total. "
        "Repeated deletions are safe and return `liked: false` with the current "
        "count."
    ),
    responses={
        200: {
            "description": "The caller's like state and the authoritative count.",
            "content": {
                "application/json": {
                    "example": {
                        "articleId": "6f1c2f4a-5b1a-4a0e-9d31-8b1b0f3c9a10",
                        "liked": False,
                        "likesCount": 312,
                    }
                }
            },
        },
        401: AUTH_REQUIRED,
        404: NOT_FOUND,
        422: VALIDATION,
    },
)
def unlike_article(
    article_id: uuid.UUID,
    current_user: CurrentUser,
    reader_service: ReaderServiceDep,
) -> LikeResponse:
    liked_id, liked, count = reader_service.unlike(article_id, current_user)
    return LikeResponse(article_id=liked_id, liked=liked, likes_count=count)


@router.get(
    "/articles/{article_id}/like-status",
    response_model=LikeStatusResponse,
    summary="Get like status for an article",
    description=(
        "Returns the public like total for everyone, and the caller's own "
        "`liked` flag only when authenticated. Anonymous callers always receive "
        "`liked: false`. Drafts are 404 to anonymous callers."
    ),
    responses={
        200: {
            "description": "Like state for the caller plus the public total.",
            "content": {
                "application/json": {
                    "example": {
                        "articleId": "6f1c2f4a-5b1a-4a0e-9d31-8b1b0f3c9a10",
                        "liked": True,
                        "likesCount": 313,
                    }
                }
            },
        },
        404: NOT_FOUND,
        422: VALIDATION,
    },
)
def get_like_status(
    article_id: uuid.UUID,
    reader_service: ReaderServiceDep,
    current_user: OptionalUser,
) -> LikeStatusResponse:
    liked_id, liked, count = reader_service.like_status(article_id, current_user)
    return LikeStatusResponse(article_id=liked_id, liked=liked, likes_count=count)


@router.get(
    "/users/me/likes",
    response_model=ArticleListResponse,
    summary="List my liked articles",
    description=(
        "Paginated, most recently liked first. This is the read side of the "
        "like model; it exists so the client can hydrate heart states for a page "
        "of articles without one status request per card."
    ),
    responses={
        200: {"description": "A page of liked articles."},
        401: AUTH_REQUIRED,
        422: VALIDATION,
    },
)
def list_my_likes(
    current_user: CurrentUser,
    reader_service: ReaderServiceDep,
    page: PAGE = 1,
    page_size: PAGE_SIZE = 12,
    sort: Annotated[str, Query(pattern="^(recent|oldest)$")] = "recent",
) -> ArticleListResponse:
    items, total = reader_service.list_liked(
        current_user, page=page, page_size=page_size, sort=sort
    )
    return article_page(items, total, page, page_size)
