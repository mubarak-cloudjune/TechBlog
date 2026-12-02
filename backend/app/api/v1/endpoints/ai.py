"""AI-assisted editorial metadata (Google Gemini).

The endpoint returns suggestions only. It never writes to the database and can
never publish an article: the author reviews the response and saves accepted
fields through the normal article endpoint.
"""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.api.dependencies import AiMetadataServiceDep, AiServiceDep, CurrentUser
from app.api.v1.endpoints.docs import AUTH_REQUIRED, FORBIDDEN, VALIDATION
from app.core.config import get_settings
from app.core.permissions import WRITING_ROLES, require_roles
from app.core.ratelimit import enforce_rate_limit
from app.schemas.ai import AiMetadataRequest, AiMetadataResponse, AiStatusResponse

router = APIRouter(prefix="/ai", tags=["AI Metadata"])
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
        "description": "No server-side Gemini key is configured.",
        "content": {
            "application/json": {
                "example": {
                    "error": {
                        "code": "AI_NOT_CONFIGURED",
                        "message": "AI metadata generation is not configured on this server.",
                    },
                    "message": "AI metadata generation is not configured on this server.",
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
        "Public readiness probe. Reports whether a server-side Gemini key is "
        "configured and which AI feature is available. The key itself is never "
        "returned, logged or exposed to the browser."
    ),
    responses={200: {"description": "Safe, non-secret AI status."}},
)
def read_ai_status(ai_service: AiServiceDep) -> AiStatusResponse:
    return AiStatusResponse.model_validate(ai_service.status())


@router.post(
    "/metadata",
    response_model=AiMetadataResponse,
    summary="Suggest article metadata with Gemini",
    description=(
        "Generates a title, subtitle, excerpt, SEO description, existing tags, "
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
