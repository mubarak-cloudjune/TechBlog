"""Category endpoints: public taxonomy reads, editor-only management."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.dependencies import ArticleServiceDep, CategoryServiceDep, CurrentUser
from app.api.v1.endpoints.common import article_page
from app.api.v1.endpoints.docs import AUTH_REQUIRED, CONFLICT, FORBIDDEN, NOT_FOUND, VALIDATION
from app.repositories.article_repository import SortKey
from app.schemas.article import ArticleListResponse
from app.schemas.category import CategoryCreate, CategoryListResponse, CategoryResponse, CategoryUpdate
from app.schemas.common import MessageResponse

router = APIRouter(prefix="/categories", tags=["Categories"])

_PAGE = Annotated[int, Query(ge=1)]
_PAGE_SIZE = Annotated[int, Query(alias="pageSize", ge=1, le=50)]


@router.get(
    "",
    response_model=CategoryListResponse,
    summary="List categories",
    description=(
        "Every category with its published `articleCount`, ordered by name. "
        "`shortName` and `tone` are presentation values derived from the name/slug "
        "so the frontend chips render consistently."
    ),
    responses={200: {"description": "All categories."}},
)
def list_categories(category_service: CategoryServiceDep) -> CategoryListResponse:
    items = category_service.list()
    return CategoryListResponse(items=items, total=len(items))


@router.get(
    "/{slug}",
    response_model=CategoryResponse,
    summary="Get a category",
    description="Category details including the number of published articles.",
    responses={200: {"description": "The category."}, 404: NOT_FOUND},
)
def get_category(slug: str, category_service: CategoryServiceDep) -> CategoryResponse:
    return category_service.get_detail(slug)


@router.get(
    "/{slug}/articles",
    response_model=ArticleListResponse,
    summary="List a category's published articles",
    description="Paginated, sortable and searchable listing scoped to one category slug.",
    responses={200: {"description": "A page of articles."}, 404: NOT_FOUND, 422: VALIDATION},
)
def list_category_articles(
    slug: str,
    article_service: ArticleServiceDep,
    category_service: CategoryServiceDep,
    page: _PAGE = 1,
    page_size: _PAGE_SIZE = 12,
    sort: Annotated[SortKey, Query()] = "latest",
    search: Annotated[str | None, Query(max_length=200)] = None,
) -> ArticleListResponse:
    category_service.get_by_slug(slug)  # 404 when the category does not exist
    items, total = article_service.list(
        page=page, page_size=page_size, sort=sort, category=slug, search=search
    )
    return article_page(items, total, page, page_size)


@router.post(
    "",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a category",
    description="**Editors and admins only.** The slug is derived from the name unless supplied.",
    responses={
        201: {"description": "Category created."},
        401: AUTH_REQUIRED,
        403: FORBIDDEN,
        409: CONFLICT,
        422: VALIDATION,
    },
)
def create_category(
    payload: CategoryCreate,
    current_user: CurrentUser,
    category_service: CategoryServiceDep,
) -> CategoryResponse:
    category = category_service.create(payload, current_user)
    return category_service.get_detail(category.slug)


@router.patch(
    "/{category_id}",
    response_model=CategoryResponse,
    summary="Update a category",
    description="**Editors and admins only.** Name and slug must stay unique (409 otherwise).",
    responses={
        200: {"description": "The updated category."},
        401: AUTH_REQUIRED,
        403: FORBIDDEN,
        404: NOT_FOUND,
        409: CONFLICT,
        422: VALIDATION,
    },
)
def update_category(
    category_id: uuid.UUID,
    payload: CategoryUpdate,
    current_user: CurrentUser,
    category_service: CategoryServiceDep,
) -> CategoryResponse:
    category = category_service.update(category_id, payload, current_user)
    return category_service.get_detail(category.slug)


@router.delete(
    "/{category_id}",
    response_model=MessageResponse,
    summary="Delete a category",
    description=(
        "**Editors and admins only.** Refused with 409 `CATEGORY_IN_USE` while any "
        "article (draft or published) references the category, so articles are "
        "never deleted as a side effect."
    ),
    responses={
        200: {"description": "Category deleted."},
        401: AUTH_REQUIRED,
        403: FORBIDDEN,
        404: NOT_FOUND,
        409: CONFLICT,
    },
)
def delete_category(
    category_id: uuid.UUID,
    current_user: CurrentUser,
    category_service: CategoryServiceDep,
) -> MessageResponse:
    category_service.delete(category_id, current_user)
    return MessageResponse(message="Category deleted")
