"""Groq-powered article assistance and local BGE-M3 retrieval.

Generated writing metadata remains a user-reviewed suggestion and is never
saved or published automatically.
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from sqlalchemy import func, select

from app.api.dependencies import (
    AiMetadataServiceDep,
    AiServiceDep,
    ArticleAiServiceDep,
    ArticleServiceDep,
    CurrentUser,
    OptionalUser,
)
from app.api.v1.endpoints.docs import AUTH_REQUIRED, FORBIDDEN, VALIDATION
from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.core.permissions import EDITORIAL_ROLES, WRITING_ROLES, require_roles
from app.core.ratelimit import enforce_rate_limit
from app.database.dependencies import SessionDep
from app.models.article import Article, ArticleStatus
from app.models.article_embedding import ArticleEmbedding
from app.repositories.article_embedding_repository import vector_storage_available
from app.schemas.ai import (
    AiMetadataRequest,
    AiMetadataResponse,
    AiStatusResponse,
    EmbeddingStatusResponse,
    ArticleAiResponse,
    ArticleChatRequest,
    ArticleExplainRequest,
    ArticleSummaryRequest,
)

router = APIRouter(prefix="/ai", tags=["AI"])
settings = get_settings()

_AI_ERRORS = {
    429: {
        "description": "The per-user AI budget or the provider quota is exhausted.",
        "content": {
            "application/json": {
                "example": {
                    "error": {"code": "RATE_LIMITED", "message": "Too many requests."},
                    "message": "Too many requests.",
                }
            }
        },
    },
    502: {
        "description": "The AI provider returned an error, timed out or malformed JSON.",
        "content": {
            "application/json": {
                "example": {
                    "error": {
                        "code": "AI_PROVIDER_ERROR",
                        "message": "The AI provider could not produce usable metadata.",
                    },
                    "message": "The AI provider could not produce usable metadata.",
                }
            }
        },
    },
    503: {
        "description": "No server-side Groq key is configured.",
        "content": {
            "application/json": {
                "example": {
                    "error": {
                        "code": "AI_NOT_CONFIGURED",
                        "message": "AI assistance is not configured on this server.",
                    },
                    "message": "AI assistance is not configured on this server.",
                }
            }
        },
    },
}


@router.get(
    "/status",
    response_model=AiStatusResponse,
    summary="Read AI readiness",
    description=(
        "Public readiness probe for Groq text generation and local BGE-M3 "
        "embeddings. API keys and vector values are never returned."
    ),
    responses={200: {"description": "Safe, non-secret AI status."}},
)
def read_ai_status(ai_service: AiServiceDep) -> AiStatusResponse:
    return AiStatusResponse.model_validate(ai_service.status())


@router.get(
    "/embeddings/status",
    response_model=EmbeddingStatusResponse,
    summary="Read article embedding backfill status",
    responses={401: AUTH_REQUIRED, 403: FORBIDDEN},
)
def embedding_status(db: SessionDep, current_user: CurrentUser) -> EmbeddingStatusResponse:
    require_roles(current_user, EDITORIAL_ROLES, action="view embedding status")
    settings = get_settings()
    published = int(
        db.scalar(
            select(func.count()).select_from(Article).where(
                Article.status == ArticleStatus.PUBLISHED.value
            )
        )
        or 0
    )
    embedded = 0
    if vector_storage_available(db):
        embedded = int(
            db.scalar(
                select(func.count(func.distinct(ArticleEmbedding.article_id)))
                .join(Article, Article.id == ArticleEmbedding.article_id)
                .where(
                    Article.status == ArticleStatus.PUBLISHED.value,
                    ArticleEmbedding.model_name == settings.embedding_model,
                )
            )
            or 0
        )
    return EmbeddingStatusResponse(
        model=settings.embedding_model,
        dimension=settings.embedding_dimension,
        published_articles=published,
        embedded_articles=embedded,
        articles_missing_embeddings=max(0, published - embedded),
    )


@router.post(
    "/metadata",
    response_model=AiMetadataResponse,
    summary="Suggest article metadata with Groq",
    description=(
        "Uses Groq to suggest a title, subtitle, excerpt, SEO description, existing tags, "
        "category, reading level and reading time from a draft body.\n\n"
        "**Authorization:** `author`, `editor` or `admin`; readers receive 403.\n\n"
        "**Safety:** the key stays server-side, the input is size-limited, the "
        "provider call has a timeout, and the response is validated before it is "
        "returned. Nothing is persisted and nothing is published.\n\n"
        "**Rate limit:** a small per-account budget protects the shared provider "
        "quota; exhausting it returns 429 with `Retry-After`."
    ),
    responses={
        200: {"description": "Validated metadata suggestions."},
        401: AUTH_REQUIRED,
        403: FORBIDDEN,
        422: VALIDATION,
        **_AI_ERRORS,
    },
)
def generate_metadata(
    payload: AiMetadataRequest,
    request: Request,
    current_user: CurrentUser,
    ai_service: AiMetadataServiceDep,
) -> AiMetadataResponse:
    require_roles(current_user, WRITING_ROLES, action="generate AI metadata")
    enforce_rate_limit(
        request,
        bucket="ai-metadata",
        subject=str(current_user.id),
        limit=settings.rate_limit_ai_metadata,
        window_seconds=settings.rate_limit_ai_metadata_window_seconds,
    )
    return ai_service.generate(payload)


def _article_for_ai(slug: str, article_service: ArticleServiceDep, current_user: OptionalUser):
    article = article_service.get_by_slug(slug, current_user)
    if article.status != ArticleStatus.PUBLISHED.value:
        raise NotFoundError("Article not found")
    return article


def _limit_ai_article_request(request: Request, current_user: OptionalUser) -> None:
    subject = (
        str(current_user.id)
        if current_user is not None
        else request.client.host if request.client else "anonymous"
    )
    enforce_rate_limit(
        request,
        bucket="ai-article",
        subject=subject,
        limit=settings.rate_limit_ai_metadata,
        window_seconds=settings.rate_limit_ai_metadata_window_seconds,
    )


@router.post(
    "/articles/{slug}/chat",
    response_model=ArticleAiResponse,
    summary="Ask a question grounded in a published article",
    responses={401: AUTH_REQUIRED, 404: {"description": "Article not found."}, **_AI_ERRORS},
)
def chat_about_article(
    slug: str,
    payload: ArticleChatRequest,
    request: Request,
    article_service: ArticleServiceDep,
    current_user: OptionalUser,
    ai_service: ArticleAiServiceDep,
) -> ArticleAiResponse:
    _limit_ai_article_request(request, current_user)
    article = _article_for_ai(slug, article_service, current_user)
    return ai_service.chat(article, payload)


@router.post(
    "/articles/{slug}/summarize",
    response_model=ArticleAiResponse,
    summary="Summarize a published article",
    responses={401: AUTH_REQUIRED, 404: {"description": "Article not found."}, **_AI_ERRORS},
)
def summarize_article(
    slug: str,
    payload: ArticleSummaryRequest,
    request: Request,
    article_service: ArticleServiceDep,
    current_user: OptionalUser,
    ai_service: ArticleAiServiceDep,
) -> ArticleAiResponse:
    _limit_ai_article_request(request, current_user)
    article = _article_for_ai(slug, article_service, current_user)
    return ai_service.summarize(article, payload.style)


@router.post(
    "/articles/{slug}/explain",
    response_model=ArticleAiResponse,
    summary="Explain a concept using a published article",
    responses={401: AUTH_REQUIRED, 404: {"description": "Article not found."}, **_AI_ERRORS},
)
def explain_article(
    slug: str,
    payload: ArticleExplainRequest,
    request: Request,
    article_service: ArticleServiceDep,
    current_user: OptionalUser,
    ai_service: ArticleAiServiceDep,
) -> ArticleAiResponse:
    _limit_ai_article_request(request, current_user)
    article = _article_for_ai(slug, article_service, current_user)
    return ai_service.explain(article, payload)
