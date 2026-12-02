"""Authoring studio endpoints.

These routes only *read* studio state. Every write goes through the existing
article endpoints (`POST /articles`, `PATCH /articles/{id}`, the publishing
workflow, `DELETE /articles/{id}`), so ownership and role rules are never
duplicated.

The listing is deliberately separate from the public `/articles` feed: drafts
and in-review work must be visible to their owner (and to editors) but never to
readers.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.api.dependencies import ArticleServiceDep, CurrentUser
from app.api.v1.endpoints.common import PAGE, PAGE_SIZE, article_page
from app.api.v1.endpoints.docs import AUTH_REQUIRED, FORBIDDEN, NOT_FOUND, VALIDATION
from app.core.permissions import WRITING_ROLES
from app.repositories.author_repository import AuthorRepository
from app.schemas.article import ArticleListResponse, ArticleResponse
from app.schemas.studio import StudioProfileResponse
from app.services.serializers import article_to_response

router = APIRouter(prefix="/studio", tags=["Authoring Studio"])

_StudioStatus = Literal["draft", "in_review", "published", "archived"]


@router.get(
    "/me",
    response_model=StudioProfileResponse,
    summary="Get my authoring context",
    description=(
        "Tells the studio whether the caller can write and whether an author "
        "profile is linked. Authors need a profile before `POST /articles`; an "
        "editor/admin can also write on behalf of an existing contributor."
    ),
    responses={200: {"description": "Studio context."}, 401: AUTH_REQUIRED},
)
def read_studio_profile(
    current_user: CurrentUser,
    article_service: ArticleServiceDep,
) -> StudioProfileResponse:
    author = AuthorRepository(article_service.db).get_by_user_id(current_user.id)
    return StudioProfileResponse(
        user_id=current_user.id,
        role=current_user.role,
        can_write=current_user.role in WRITING_ROLES,
        has_author_profile=author is not None,
        author_id=author.id if author else None,
        author_slug=author.slug if author else None,
        author_name=author.name if author else None,
    )


@router.get(
    "/articles",
    response_model=ArticleListResponse,
    summary="List articles in my studio",
    description=(
        "Authors see only their own articles, in every status. Editors and "
        "admins see the entire workspace, which doubles as the review queue. "
        "The public `/articles` feed always remains published-only."
    ),
    responses={
        200: {"description": "A page of the caller's articles."},
        401: AUTH_REQUIRED,
        403: FORBIDDEN,
        422: VALIDATION,
    },
)
def list_studio_articles(
    current_user: CurrentUser,
    article_service: ArticleServiceDep,
    page: PAGE = 1,
    page_size: PAGE_SIZE = 12,
    article_status: Annotated[
        _StudioStatus | None,
        Query(alias="status", description="Filter by workflow status."),
    ] = None,
) -> ArticleListResponse:
    statuses = [article_status] if article_status else None
    items, total = article_service.list_owned(
        current_user,
        page=page,
        page_size=page_size,
        statuses=statuses,
    )
    return article_page(items, total, page, page_size)


@router.get(
    "/articles/{article_id}",
    response_model=ArticleResponse,
    summary="Read one studio article",
    description=(
        "Loads an article by id for editing. Draft and in-review work is only "
        "returned to its owner or to an editor/admin; everybody else gets 404."
    ),
    responses={
        200: {"description": "The article, including its current status."},
        401: AUTH_REQUIRED,
        404: NOT_FOUND,
    },
)
def read_studio_article(
    article_id: uuid.UUID,
    current_user: CurrentUser,
    article_service: ArticleServiceDep,
) -> ArticleResponse:
    return article_to_response(article_service.get_by_id(article_id, current_user))
