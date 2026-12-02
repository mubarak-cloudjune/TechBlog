"""Tag endpoints: public reads, editor-only management."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.dependencies import ArticleServiceDep, CurrentUser, TagServiceDep
from app.api.v1.endpoints.common import article_page
from app.api.v1.endpoints.docs import AUTH_REQUIRED, CONFLICT, FORBIDDEN, NOT_FOUND, VALIDATION
from app.repositories.article_repository import SortKey
from app.schemas.article import ArticleListResponse
from app.schemas.common import MessageResponse
from app.schemas.tag import TagCreate, TagListResponse, TagResponse, TagUpdate
from app.services.serializers import tag_to_response

router = APIRouter(prefix="/tags", tags=["Tags"])

_PAGE = Annotated[int, Query(ge=1)]
_PAGE_SIZE = Annotated[int, Query(alias="pageSize", ge=1, le=50)]


@router.get(
    "",
    response_model=TagListResponse,
    summary="List tags",
    description="Every tag with the number of published articles carrying it.",
    responses={200: {"description": "All tags."}},
)
def list_tags(tag_service: TagServiceDep) -> TagListResponse:
    items = tag_service.list()
    return TagListResponse(items=items, total=len(items))


@router.get(
    "/{slug}",
    response_model=TagResponse,
    summary="Get a tag",
    description="Tag details by slug.",
    responses={200: {"description": "The tag."}, 404: NOT_FOUND},
)
def get_tag(slug: str, tag_service: TagServiceDep) -> TagResponse:
    return tag_service.get_detail(slug)


@router.get(
    "/{slug}/articles",
    response_model=ArticleListResponse,
    summary="List a tag's published articles",
    description="Paginated, sortable and searchable listing of published articles carrying the tag.",
    responses={200: {"description": "A page of articles."}, 404: NOT_FOUND, 422: VALIDATION},
)
def list_tag_articles(
    slug: str,
    article_service: ArticleServiceDep,
    tag_service: TagServiceDep,
    page: _PAGE = 1,
    page_size: _PAGE_SIZE = 12,
    sort: Annotated[SortKey, Query()] = "latest",
    search: Annotated[str | None, Query(max_length=200)] = None,
) -> ArticleListResponse:
    tag_service.get_by_slug(slug)  # 404 when the tag does not exist
    items, total = article_service.list(
        page=page, page_size=page_size, sort=sort, tag=slug, search=search
    )
    return article_page(items, total, page, page_size)


@router.post(
    "",
    response_model=TagResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a tag",
    description="**Editors and admins only.** Names and slugs are unique (409 otherwise).",
    responses={
        201: {"description": "Tag created."},
        401: AUTH_REQUIRED,
        403: FORBIDDEN,
        409: CONFLICT,
        422: VALIDATION,
    },
)
def create_tag(
    payload: TagCreate,
    current_user: CurrentUser,
    tag_service: TagServiceDep,
) -> TagResponse:
    return tag_to_response(tag_service.create(payload, current_user))


@router.patch(
    "/{tag_id}",
    response_model=TagResponse,
    summary="Update a tag",
    description="**Editors and admins only.** Renaming keeps existing article links intact.",
    responses={
        200: {"description": "The updated tag."},
        401: AUTH_REQUIRED,
        403: FORBIDDEN,
        404: NOT_FOUND,
        409: CONFLICT,
        422: VALIDATION,
    },
)
def update_tag(
    tag_id: uuid.UUID,
    payload: TagUpdate,
    current_user: CurrentUser,
    tag_service: TagServiceDep,
) -> TagResponse:
    return tag_to_response(tag_service.update(tag_id, payload, current_user))


@router.delete(
    "/{tag_id}",
    response_model=MessageResponse,
    summary="Delete a tag",
    description=(
        "**Editors and admins only.** Deleting a tag detaches it from its "
        "articles (`article_tags` cascade); the articles themselves are untouched."
    ),
    responses={
        200: {"description": "Tag deleted."},
        401: AUTH_REQUIRED,
        403: FORBIDDEN,
        404: NOT_FOUND,
    },
)
def delete_tag(
    tag_id: uuid.UUID,
    current_user: CurrentUser,
    tag_service: TagServiceDep,
) -> MessageResponse:
    tag_service.delete(tag_id, current_user)
    return MessageResponse(message="Tag deleted")
