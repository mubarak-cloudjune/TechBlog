"""Article endpoints: discovery, authoring and the publishing workflow.

Public reads (list, detail, featured, trending) never return a non-published
article; an authenticated editor/admin or the owning author may preview their
own unpublished work through the detail endpoint.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Query, status

from app.api.dependencies import ArticleServiceDep, CurrentUser, OptionalUser
from app.api.v1.endpoints.common import article_page
from app.api.v1.endpoints.docs import (
    ARTICLE_EXAMPLE,
    AUTH_REQUIRED,
    CONFLICT,
    FORBIDDEN,
    NOT_FOUND,
    VALIDATION,
    error_doc,
)
from app.repositories.article_repository import SortKey
from app.schemas.article import (
    ArticleCreate,
    ArticleDeleteResponse,
    ArticleListResponse,
    ArticleResponse,
    ArticleUpdate,
)
from app.services.serializers import article_to_response

router = APIRouter(prefix="/articles", tags=["Articles"])

_PAGE = Annotated[int, Query(ge=1, description="1-based page number.")]
_PAGE_SIZE = Annotated[
    int, Query(alias="pageSize", ge=1, le=50, description="Items per page (max 50).")
]


@router.get(
    "",
    response_model=ArticleListResponse,
    summary="List published articles",
    description=(
        "Paginated discovery feed. Only `published` articles are returned, newest "
        "first by default.\n\n"
        "Filter with `category`, `authorId` or `tag` (all slugs/UUIDs), and "
        "full-text search with `search` (title, subtitle, excerpt and tag names; "
        "PostgreSQL FTS with `websearch_to_tsquery`). Filters combine with AND.\n\n"
        "Sorting: `latest` (default), `oldest`, `popular` (likes, then views), "
        "`most_viewed` (views, then likes)."
    ),
    responses={
        200: {"description": "A page of published articles plus pagination metadata."},
        422: VALIDATION,
    },
    openapi_extra={"x-example-response": {"items": [ARTICLE_EXAMPLE]}},
)
def list_articles(
    article_service: ArticleServiceDep,
    page: _PAGE = 1,
    page_size: _PAGE_SIZE = 12,
    category: Annotated[str | None, Query(max_length=150)] = None,
    search: Annotated[str | None, Query(max_length=200)] = None,
    sort: Annotated[SortKey, Query(description="latest | oldest | popular | most_viewed")] = "latest",
    author_id: Annotated[uuid.UUID | None, Query(alias="authorId")] = None,
    tag: Annotated[str | None, Query(max_length=150)] = None,
) -> ArticleListResponse:
    items, total = article_service.list(
        page=page,
        page_size=page_size,
        sort=sort,
        category=category,
        tag=tag,
        author_id=author_id,
        search=search,
    )
    return article_page(items, total, page, page_size)


@router.get(
    "/mine",
    response_model=ArticleListResponse,
    summary="List articles available in the authoring studio",
    description=(
        "Authors see their own articles in every status. Editors and admins see "
        "all articles. Readers are forbidden."
    ),
    responses={401: AUTH_REQUIRED, 403: FORBIDDEN, 422: VALIDATION},
)
def list_my_articles(
    current_user: CurrentUser,
    article_service: ArticleServiceDep,
    page: _PAGE = 1,
    page_size: _PAGE_SIZE = 12,
) -> ArticleListResponse:
    items, total = article_service.list_for_author(
        current_user=current_user, page=page, page_size=page_size
    )
    return article_page(items, total, page, page_size)


@router.get(
    "/featured",
    response_model=ArticleListResponse,
    summary="List featured articles",
    description=(
        "Published articles flagged `isFeatured` by an editor. Newest first. "
        "The flag is editorial metadata and is not honoured from author payloads."
    ),
    responses={200: {"description": "A page of featured articles."}, 422: VALIDATION},
)
def list_featured_articles(
    article_service: ArticleServiceDep,
    page: _PAGE = 1,
    page_size: _PAGE_SIZE = 12,
) -> ArticleListResponse:
    items, total = article_service.list(
        page=page, page_size=page_size, featured=True, sort="latest"
    )
    return article_page(items, total, page, page_size)


@router.get(
    "/trending",
    response_model=list[ArticleResponse],
    summary="List trending articles",
    description=(
        "Published articles ordered by a deterministic score:\n\n"
        "`score = viewsCount + 5 * likesCount`, ties broken by `publishedAt` "
        "descending. Each item carries its 1-based `trendingRank`. No engagement "
        "is invented: `viewsCount`/`likesCount` are stored counters, and "
        "`trendingDelta` stays `null` until historical snapshots exist."
    ),
    responses={200: {"description": "Ranked published articles (plain array)."}, 422: VALIDATION},
)
def list_trending_articles(
    article_service: ArticleServiceDep,
    limit: Annotated[int, Query(ge=1, le=20, description="How many to return (max 20).")] = 6,
) -> list[ArticleResponse]:
    return [article_to_response(article, trending_rank=rank) for article, rank in article_service.trending(limit=limit)]


@router.get(
    "/mine",
    response_model=ArticleListResponse,
    summary="List my articles",
    description=(
        "Returns all articles authored by the signed-in user across all statuses "
        "(`draft`, `in_review`, `published`, `archived`)."
    ),
    responses={200: {"description": "A page of the caller's articles."}, 401: AUTH_REQUIRED},
)
def list_my_articles(
    current_user: CurrentUser,
    article_service: ArticleServiceDep,
    page: _PAGE = 1,
    page_size: _PAGE_SIZE = 20,
    status_filter: Annotated[str | None, Query(alias="status", max_length=20)] = None,
) -> ArticleListResponse:
    items, total = article_service.list_mine(
        current_user, page=page, page_size=page_size, status=status_filter
    )
    return article_page(items, total, page, page_size)


@router.get(
    "/{slug}",
    response_model=ArticleResponse,
    summary="Get an article by slug",
    description=(
        "Returns the full article: structured `sections` (JSONB, never a string), "
        "author summary, category, tags and publication metadata.\n\n"
        "Only published articles are public; drafts and in-review work return 404 "
        "to anonymous readers and readers, but are visible to editors, admins and "
        "the author who owns them."
    ),
    responses={
        200: {
            "description": "The article.",
            "content": {"application/json": {"example": ARTICLE_EXAMPLE}},
        },
        404: NOT_FOUND,
    },
)
def get_article(
    slug: str,
    article_service: ArticleServiceDep,
    current_user: OptionalUser,
) -> ArticleResponse:
    return article_to_response(article_service.get_by_slug(slug, current_user))


@router.post(
    "",
    response_model=ArticleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create an article",
    description=(
        "Creates a draft (or submits straight to review with `status: \"in_review\"`).\n\n"
        "**Authorization:** `author`, `editor` or `admin`. A reader receives 403.\n\n"
        "- authors may only write as their own author profile (403 "
        "`AUTHOR_PROFILE_REQUIRED` until one exists);\n"
        "- editors/admins may pass `authorId` to publish on behalf of a contributor;\n"
        "- `isFeatured` is only honoured for editors/admins;\n"
        "- `category` must be an existing category slug and every tag must exist;\n"
        "- the slug is derived from the title (uniquified) unless supplied.\n\n"
        "Publishing cannot be requested here: send `draft` or `in_review` and use "
        "`POST /articles/{id}/publish`."
    ),
    responses={
        201: {"description": "Article created.", "content": {"application/json": {"example": ARTICLE_EXAMPLE}}},
        401: AUTH_REQUIRED,
        403: FORBIDDEN,
        409: CONFLICT,
        422: VALIDATION,
    },
)
def create_article(
    payload: ArticleCreate,
    current_user: CurrentUser,
    article_service: ArticleServiceDep,
) -> ArticleResponse:
    return article_to_response(article_service.create(payload, current_user))


@router.patch(
    "/{article_id}",
    response_model=ArticleResponse,
    summary="Update an article",
    description=(
        "Partial update: only the fields present in the body change. Sending "
        "`status` or `authorId` is rejected with 422 (workflow goes through the "
        "dedicated endpoints).\n\n"
        "**Authorization:** editors/admins, or the author who owns the article."
    ),
    responses={
        200: {"description": "The updated article."},
        401: AUTH_REQUIRED,
        403: FORBIDDEN,
        404: NOT_FOUND,
        409: CONFLICT,
        422: VALIDATION,
    },
)
def update_article(
    article_id: uuid.UUID,
    payload: ArticleUpdate,
    current_user: CurrentUser,
    article_service: ArticleServiceDep,
) -> ArticleResponse:
    return article_to_response(article_service.update(article_id, payload, current_user))


@router.delete(
    "/{article_id}",
    response_model=ArticleDeleteResponse,
    summary="Delete or archive an article",
    description=(
        "Drafts (and already-archived articles) are deleted. Published or "
        "in-review articles are **archived** instead so published content is "
        "never lost by an accidental delete; the response says which happened."
    ),
    responses={
        200: {"description": "Deleted, or archived (`archived: true`)."},
        401: AUTH_REQUIRED,
        403: FORBIDDEN,
        404: NOT_FOUND,
    },
)
def delete_article(
    article_id: uuid.UUID,
    current_user: CurrentUser,
    article_service: ArticleServiceDep,
) -> ArticleDeleteResponse:
    result = article_service.delete(article_id, current_user)
    archived = bool(result["archived"])
    return ArticleDeleteResponse(
        id=result["id"],  # type: ignore[arg-type]
        archived=archived,
        status=result["status"],  # type: ignore[arg-type]
        message="Article archived" if archived else "Article deleted",
    )


def _workflow_responses() -> dict[int | str, dict[str, Any]]:
    return {
        200: {"description": "The article in its new status."},
        401: AUTH_REQUIRED,
        403: FORBIDDEN,
        404: NOT_FOUND,
        409: error_doc(
            "The article cannot move to the requested status from its current one.",
            code="INVALID_STATUS_TRANSITION",
            message="Only draft articles can be submitted for review.",
        ),
    }


@router.post(
    "/{article_id}/submit-review",
    response_model=ArticleResponse,
    tags=["Publishing"],
    summary="Submit an article for review",
    description=(
        "`draft → in_review`. The owning author or an editor/admin. Any other "
        "starting status returns 409 `INVALID_STATUS_TRANSITION`."
    ),
    responses=_workflow_responses(),
)
def submit_article_for_review(
    article_id: uuid.UUID,
    current_user: CurrentUser,
    article_service: ArticleServiceDep,
) -> ArticleResponse:
    return article_to_response(article_service.submit_review(article_id, current_user))


@router.post(
    "/{article_id}/publish",
    response_model=ArticleResponse,
    tags=["Publishing"],
    summary="Publish an article",
    description=(
        "`draft | in_review | archived → published`. **Editors and admins only.** "
        "`publishedAt` is stamped once and preserved on re-publish; a second "
        "publish of an already-published article returns 409."
    ),
    responses=_workflow_responses(),
)
def publish_article(
    article_id: uuid.UUID,
    current_user: CurrentUser,
    article_service: ArticleServiceDep,
) -> ArticleResponse:
    return article_to_response(article_service.publish(article_id, current_user))


@router.post(
    "/{article_id}/archive",
    response_model=ArticleResponse,
    tags=["Publishing"],
    summary="Archive an article",
    description=(
        "`published | in_review → archived`. **Editors and admins only.** "
        "Archived articles disappear from every public listing and from "
        "featured/trending, but their content is retained."
    ),
    responses=_workflow_responses(),
)
def archive_article(
    article_id: uuid.UUID,
    current_user: CurrentUser,
    article_service: ArticleServiceDep,
) -> ArticleResponse:
    return article_to_response(article_service.archive(article_id, current_user))
