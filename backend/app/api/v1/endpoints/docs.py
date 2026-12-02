"""Shared OpenAPI error documentation for the Phase 3 endpoints.

Every endpoint documents the errors it can actually produce, in the same
envelope the handlers emit: `{"error": {"code", "message"}, "message"}`.
"""

from __future__ import annotations

from typing import Any

from app.schemas.common import ErrorResponse


def error_doc(description: str, *, code: str, message: str) -> dict[str, Any]:
    return {
        "model": ErrorResponse,
        "description": description,
        "content": {
            "application/json": {
                "example": {
                    "error": {"code": code, "message": message},
                    "message": message,
                }
            }
        },
    }


AUTH_REQUIRED = error_doc(
    "Authentication required (HttpOnly access cookie or bearer token).",
    code="UNAUTHORIZED",
    message="Not authenticated",
)
FORBIDDEN = error_doc(
    "Authenticated, but the role or ownership check failed.",
    code="PERMISSION_DENIED",
    message="You do not have permission to perform this action.",
)
NOT_FOUND = error_doc(
    "Resource not found, or not visible to the caller.",
    code="RESOURCE_NOT_FOUND",
    message="Article not found",
)
VALIDATION = error_doc(
    "Payload or query validation failed.",
    code="VALIDATION_ERROR",
    message="Request validation failed.",
)
CONFLICT = error_doc(
    "The request conflicts with the current state (duplicate slug, invalid workflow transition).",
    code="RESOURCE_CONFLICT",
    message="The resource already exists.",
)

ARTICLE_EXAMPLE: dict[str, Any] = {
    "id": "6f1c2f4a-5b1a-4a0e-9d31-8b1b0f3c9a10",
    "slug": "speculative-decoding-at-scale",
    "title": "Speculative Decoding at Scale",
    "subtitle": "Draft models, verification, and the cost of a rejected token.",
    "excerpt": "How to make a 70B model feel twice as fast without changing its output.",
    "category": "artificial-intelligence",
    "categoryId": "0d9f1f5e-2c4b-4a54-9b0d-7f6e1c2a3b4d",
    "categoryLabel": "Artificial Intelligence",
    "tone": "blue",
    "tags": ["Inference", "Transformers"],
    "tagSlugs": ["inference", "transformers"],
    "authorId": "b7f0c1d2-3e4f-4a5b-8c6d-9e0f1a2b3c4d",
    "author": {
        "id": "b7f0c1d2-3e4f-4a5b-8c6d-9e0f1a2b3c4d",
        "slug": "sameen-shaw",
        "name": "Sameen Shaw",
        "initials": "SS",
        "role": "Senior ML Engineer",
        "avatarUrl": None,
    },
    "status": "published",
    "publishedAt": "2026-11-18T09:00:00Z",
    "readingTimeMinutes": 9,
    "viewsCount": 12400,
    "likesCount": 312,
    "featured": True,
    "trendingRank": 1,
    "trendingDelta": None,
    "coverIllustration": "neural",
    "sections": [
        {
            "id": "section-1",
            "heading": "Introduction",
            "paragraphs": ["A draft model proposes tokens; the target model verifies them."],
            "callout": "Acceptance rate, not raw speed, decides the win.",
        }
    ],
}
