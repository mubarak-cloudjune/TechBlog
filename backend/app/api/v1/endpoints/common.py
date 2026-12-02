"""Response assembly shared by the article-producing endpoints."""

from __future__ import annotations

import math
import uuid

from app.models.article import Article
from app.schemas.article import ArticleListResponse
from app.services.serializers import article_to_response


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
