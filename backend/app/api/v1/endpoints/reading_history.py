"""Reading history and progress endpoints.

Progress is stored once per (reader, article): the first PUT creates the row and
every later PUT updates it (and `lastReadAt`), never appending a session.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter

from app.api.dependencies import CurrentUser, ReaderServiceDep
from app.api.v1.endpoints.common import PAGE, PAGE_SIZE, READER_SORT, total_pages
from app.api.v1.endpoints.docs import AUTH_REQUIRED, NOT_FOUND, VALIDATION
from app.schemas.reading_history import (
    ClearHistoryResponse,
    ReadingHistoryEntryResponse,
    ReadingHistoryListResponse,
    ReadingProgressRequest,
)
from app.services.serializers import reading_history_to_response

router = APIRouter(tags=["Reading History"])


@router.put(
    "/users/me/reading-history/{article_id}",
    response_model=ReadingHistoryEntryResponse,
    summary="Save reading progress",
    description=(
        "Creates or updates the caller's progress for one article.\n\n"
        "- `progressPercent` must be between 0 and 100 (validated by Pydantic and "
        "again by a database check constraint);\n"
        "- reaching 100% marks the article completed, and `completed` stays true "
        "afterwards;\n"
        "- `lastReadAt` is refreshed on every call;\n"
        "- the write is an upsert on `(user_id, article_id)`, so a duplicate row "
        "is impossible and concurrent scroll updates cannot conflict.\n\n"
        "**Authorization:** the article must be visible to the caller."
    ),
    responses={
        200: {
            "description": "The stored progress plus the article payload.",
        },
        401: AUTH_REQUIRED,
        404: NOT_FOUND,
        422: VALIDATION,
    },
)
def save_reading_progress(
    article_id: uuid.UUID,
    payload: ReadingProgressRequest,
    current_user: CurrentUser,
    reader_service: ReaderServiceDep,
) -> ReadingHistoryEntryResponse:
    article, entry = reader_service.record_progress(article_id, payload, current_user)
    return reading_history_to_response(entry, article)


@router.get(
    "/users/me/reading-history",
    response_model=ReadingHistoryListResponse,
    summary="List my reading history",
    description=(
        "Paginated history, most recently read first by default. Each entry "
        "carries `articleId`, `progressPercent`, `completed`, `lastReadAt` and "
        "the full article payload (including author and category) so the reader "
        "dashboard can render without extra requests.\n\n"
        "Articles the caller may no longer access are filtered out."
    ),
    responses={
        200: {"description": "A page of reading history entries."},
        401: AUTH_REQUIRED,
        422: VALIDATION,
    },
)
def list_reading_history(
    current_user: CurrentUser,
    reader_service: ReaderServiceDep,
    page: PAGE = 1,
    page_size: PAGE_SIZE = 12,
    sort: READER_SORT = "recent",
) -> ReadingHistoryListResponse:
    rows, total = reader_service.list_history(
        current_user, page=page, page_size=page_size, sort=sort
    )
    return ReadingHistoryListResponse(
        items=[reading_history_to_response(entry, article) for entry, article in rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages(total, page_size),
    )


@router.delete(
    "/users/me/reading-history",
    response_model=ClearHistoryResponse,
    summary="Clear my reading history",
    description=(
        "Deletes every reading-history row owned by the caller. Articles "
        "themselves are untouched, and other readers' rows are unreachable "
        "because the `user_id` comes from the session."
    ),
    responses={
        200: {
            "description": "How many history rows were removed.",
            "content": {
                "application/json": {
                    "example": {
                        "message": "Reading history cleared",
                        "deleted": 12,
                    }
                }
            },
        },
        401: AUTH_REQUIRED,
    },
)
def clear_reading_history(
    current_user: CurrentUser,
    reader_service: ReaderServiceDep,
) -> ClearHistoryResponse:
    deleted = reader_service.clear_history(current_user)
    return ClearHistoryResponse(message="Reading history cleared", deleted=deleted)
