"""Bookmark endpoints.

A bookmark is private to its owner. Both write operations are idempotent, so an
optimistic UI can retry a failed request without creating duplicates or errors.
"""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.dependencies import CurrentUser, ReaderServiceDep
from app.api.v1.endpoints.common import PAGE, PAGE_SIZE, article_page
from app.api.v1.endpoints.docs import AUTH_REQUIRED, NOT_FOUND, VALIDATION
from app.schemas.article import ArticleListResponse
from app.schemas.bookmark import BookmarkDeleteResponse, BookmarkResponse

router = APIRouter(tags=["Bookmarks"])


@router.post(
    "/articles/{article_id}/bookmark",
    response_model=BookmarkResponse,
    status_code=status.HTTP_200_OK,
    summary="Bookmark an article",
    description=(
        "Saves a published article to the caller's reading shelf.\n\n"
        "**Authorization:** any signed-in user. The article must be visible to "
        "the caller, so draft or archived work returns 404. Duplicates are "
        "harmless: repeating the request returns the same `bookmarked: true` "
        "payload (backed by a unique `(user_id, article_id)` constraint)."
    ),
    responses={
        200: {
            "description": "Bookmarked (or already bookmarked).",
            "content": {
                "application/json": {
                    "example": {
                        "message": "Article bookmarked successfully",
                        "bookmarked": True,
                        "articleId": "6f1c2f4a-5b1a-4a0e-9d31-8b1b0f3c9a10",
                    }
                }
            },
        },
        401: AUTH_REQUIRED,
        404: NOT_FOUND,
        422: VALIDATION,
    },
)
def bookmark_article(
    article_id: uuid.UUID,
    current_user: CurrentUser,
    reader_service: ReaderServiceDep,
) -> BookmarkResponse:
    saved_id = reader_service.bookmark(article_id, current_user)
    return BookmarkResponse(
        message="Article bookmarked successfully", bookmarked=True, article_id=saved_id
    )


@router.delete(
    "/articles/{article_id}/bookmark",
    response_model=BookmarkDeleteResponse,
    summary="Remove a bookmark",
    description=(
        "Removes **only the caller's** bookmark. Repeated deletion is safe and "
        "returns the same payload, so the client never has to special-case an "
        "already-removed bookmark."
    ),
    responses={
        200: {
            "description": "Bookmark removed (or was not present).",
            "content": {
                "application/json": {
                    "example": {
                        "message": "Bookmark removed",
                        "bookmarked": False,
                        "articleId": "6f1c2f4a-5b1a-4a0e-9d31-8b1b0f3c9a10",
                    }
                }
            },
        },
        401: AUTH_REQUIRED,
        404: NOT_FOUND,
        422: VALIDATION,
    },
)
def remove_bookmark(
    article_id: uuid.UUID,
    current_user: CurrentUser,
    reader_service: ReaderServiceDep,
) -> BookmarkDeleteResponse:
    removed_id = reader_service.remove_bookmark(article_id, current_user)
    return BookmarkDeleteResponse(message="Bookmark removed", article_id=removed_id)


@router.get(
    "/users/me/bookmarks",
    response_model=ArticleListResponse,
    summary="List my bookmarked articles",
    description=(
        "Paginated shelf, most recently bookmarked first. Items use the same "
        "`Article` payload as `/articles` (author and category included).\n\n"
        "Only articles the caller may read are returned: published work, plus "
        "an author's own unpublished work and, for editors/admins, anything."
    ),
    responses={
        200: {"description": "A page of bookmarked articles."},
        401: AUTH_REQUIRED,
        422: VALIDATION,
    },
)
def list_my_bookmarks(
    current_user: CurrentUser,
    reader_service: ReaderServiceDep,
    page: PAGE = 1,
    page_size: PAGE_SIZE = 12,
    sort: Annotated[str, Query(pattern="^(recent|oldest)$")] = "recent",
) -> ArticleListResponse:
    items, total = reader_service.list_bookmarks(
        current_user, page=page, page_size=page_size, sort=sort
    )
    return article_page(items, total, page, page_size)
