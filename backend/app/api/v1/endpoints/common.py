"""Response assembly shared by the article-producing endpoints."""

from __future__ import annotations

import math
import uuid
from typing import Annotated

from fastapi import Query

from app.models.article import Article
from app.schemas.article import ArticleListResponse
from app.services.serializers import article_to_response

#: Shared pagination query parameters (same names and bounds everywhere).
PAGE = Annotated[int, Query(ge=1, description="1-based page number.")]
PAGE_SIZE = Annotated[
    int, Query(alias="pageSize", ge=1, le=50, description="Items per page (max 50).")
]
READER_SORT = Annotated[
    str,
    Query(pattern="^(recent|oldest)$", description="`recent` (default) or `oldest`."),
]


def total_pages(total: int, page_size: int) -> int:
    return math.ceil(total / page_size) if total else 0


def article_page(
    items: list[Article],
    total: int,
    page: int,
    page_size: int,
    *,
    ranks: dict[uuid.UUID, int] | None = None,
) -> ArticleListResponse:
    """Wrap a page of ORM articles in the frontend's pagination envelope."""
    return ArticleListResponse(
        items=[
            article_to_response(item, trending_rank=(ranks or {}).get(item.id)) for item in items
        ],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total else 0,
    )
