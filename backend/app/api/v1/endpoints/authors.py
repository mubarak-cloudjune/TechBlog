"""Author profile endpoints.

Public responses contain profile data only — never account fields. A profile can
exist without a login, and a login can exist without a profile.
"""

from __future__ import annotations

import math
import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.dependencies import (
    ArticleServiceDep,
    AuthorServiceDep,
    CurrentUser,
)
from app.api.v1.endpoints.common import article_page
from app.api.v1.endpoints.docs import AUTH_REQUIRED, CONFLICT, FORBIDDEN, NOT_FOUND, VALIDATION
from app.repositories.article_repository import SortKey
from app.schemas.article import ArticleListResponse
from app.schemas.author import AuthorCreate, AuthorListResponse, AuthorResponse, AuthorUpdate
from app.services.serializers import author_to_response

router = APIRouter(prefix="/authors", tags=["Authors"])

AUTHOR_EXAMPLE = {
    "id": "b7f0c1d2-3e4f-4a5b-8c6d-9e0f1a2b3c4d",
    "slug": "sameen-shaw",
    "name": "Sameen Shaw",
    "initials": "SS",
    "role": "Senior ML Engineer",
    "affiliation": "Tech Blog Labs",
    "bio": "Writes about inference systems and the economics of tokens.",
    "avatarUrl": None,
    "tone": "lavender",
    "articlesCount": 12,
    "totalReads": "84.2K",
    "followersCount": 128,
    "socials": {"github": "https://github.com/example", "twitter": None, "website": None},
    "createdAt": "2026-10-01T10:00:00Z",
}

_PAGE = Annotated[int, Query(ge=1)]
_PAGE_SIZE = Annotated[int, Query(alias="pageSize", ge=1, le=50)]


@router.get(
    "",
    response_model=AuthorListResponse,
    summary="List author profiles",
    description=(
        "Paginated public directory of authors. `articlesCount` counts published "
        "articles and `totalReads` sums their views, both computed in one grouped "
        "query. Optional `search` matches name, role or affiliation."
    ),
    responses={200: {"description": "A page of author profiles."}, 422: VALIDATION},
)
def list_authors(
    author_service: AuthorServiceDep,
    page: _PAGE = 1,
    page_size: _PAGE_SIZE = 12,
    search: Annotated[str | None, Query(max_length=120)] = None,
) -> AuthorListResponse:
    items, total = author_service.list(page=page, page_size=page_size, search=search)
    return AuthorListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=math.ceil(total / page_size) if total else 0,
    )


@router.get(
    "/{slug}",
    response_model=AuthorResponse,
    summary="Get an author profile",
    description=(
        "Returns a public author profile. `followersCount` is derived from the "
        "`author_followers` records created by Phase 4; no follower data is invented."
    ),
    responses={
        200: {"description": "The profile.", "content": {"application/json": {"example": AUTHOR_EXAMPLE}}},
        404: NOT_FOUND,
    },
)
def get_author(slug: str, author_service: AuthorServiceDep) -> AuthorResponse:
    return author_service.get_detail(slug)


@router.get(
    "/{slug}/articles",
    response_model=ArticleListResponse,
    summary="List an author's published articles",
    description="Paginated, sortable listing of the author's published articles only.",
    responses={200: {"description": "A page of the author's articles."}, 404: NOT_FOUND, 422: VALIDATION},
)
def list_author_articles(
    slug: str,
    article_service: ArticleServiceDep,
    author_service: AuthorServiceDep,
    page: _PAGE = 1,
    page_size: _PAGE_SIZE = 12,
    sort: Annotated[SortKey, Query()] = "latest",
    search: Annotated[str | None, Query(max_length=200)] = None,
) -> ArticleListResponse:
    author = author_service.get_by_slug(slug)
    items, total = article_service.list(
        page=page, page_size=page_size, sort=sort, author_id=author.id, search=search
    )
    return article_page(items, total, page, page_size)


@router.post(
    "/me",
    response_model=AuthorResponse,
    summary="Activate or retrieve my author profile",
    description=(
        "Idempotently creates an author profile linked to the authenticated user "
        "(and upgrades `reader` to `author` if needed) so they can write and "
        "manage articles."
    ),
    responses={
        200: {"description": "The caller's author profile."},
        401: AUTH_REQUIRED,
    },
)
def ensure_my_author_profile(
    current_user: CurrentUser,
    author_service: AuthorServiceDep,
) -> AuthorResponse:
    author = author_service.ensure_me(current_user)
    return author_service.get_detail(author.slug)


@router.post(
    "",
    response_model=AuthorResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an author profile",
    description=(
        "Two supported flows:\n\n"
        "- **self-service onboarding** — an `author` (or editor/admin) creates "
        "their own profile; `userId` is forced to the caller and a second profile "
        "for the same account is a 409;\n"
        "- **editorial creation** — an editor/admin may create an account-less "
        "profile for a guest contributor, or link an existing account.\n\n"
        "The slug is derived from the name unless supplied."
    ),
    responses={
        201: {"description": "Profile created.", "content": {"application/json": {"example": AUTHOR_EXAMPLE}}},
        401: AUTH_REQUIRED,
        403: FORBIDDEN,
        409: CONFLICT,
        422: VALIDATION,
    },
)
def create_author(
    payload: AuthorCreate,
    current_user: CurrentUser,
    author_service: AuthorServiceDep,
) -> AuthorResponse:
    author = author_service.create(payload, current_user)
    return author_service.get_detail(author.slug)


@router.patch(
    "/{author_id}",
    response_model=AuthorResponse,
    summary="Update an author profile",
    description=(
        "Editors/admins may edit any profile; an author may edit only their own. "
        "`userId` cannot be changed (send it and the request fails validation), so "
        "ownership cannot be reassigned through this endpoint."
    ),
    responses={
        200: {"description": "The updated profile."},
        401: AUTH_REQUIRED,
        403: FORBIDDEN,
        404: NOT_FOUND,
        409: CONFLICT,
        422: VALIDATION,
    },
)
def update_author(
    author_id: uuid.UUID,
    payload: AuthorUpdate,
    current_user: CurrentUser,
    author_service: AuthorServiceDep,
) -> AuthorResponse:
    author = author_service.update(author_id, payload, current_user)
    articles_count, total_reads, followers_count = author_service.authors.stats(author.id)
    return author_to_response(
        author,
        articles_count=articles_count,
        total_reads=total_reads,
        followers_count=followers_count,
    )
