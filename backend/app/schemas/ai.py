"""AI metadata suggestion contracts.

Suggestions are *never* persisted by this endpoint. The editor decides what to
accept and saves through the normal article update endpoint, so an AI response
can never publish or silently overwrite an author's work.
"""

from __future__ import annotations

from typing import Literal

from pydantic import Field, field_validator

from app.schemas.base import CamelModel

#: Hard ceiling mirrored by `Settings.gemini_max_input_chars`.
MAX_AI_CONTENT_CHARS = 20_000

ReadingLevel = Literal["beginner", "intermediate", "advanced"]


class AiMetadataRequest(CamelModel):
    model_config = CamelModel.model_config | {"extra": "forbid"}  # type: ignore[assignment]

    title: str | None = Field(
        default=None,
        max_length=250,
        description="Optional working title. The model may improve it.",
    )
    content: str = Field(
        ...,
        min_length=40,
        max_length=MAX_AI_CONTENT_CHARS,
        description="Plain-text draft body (sections joined). Never persisted here.",
    )
    category: str | None = Field(
        default=None,
        max_length=150,
        description="Optional category slug the author already has in mind.",
    )
    tags: list[str] = Field(
        default_factory=list,
        max_length=20,
        description="Tags the draft already carries; used as context.",
    )

    @field_validator("title", "category")
    @classmethod
    def _strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @field_validator("content")
    @classmethod
    def _strip_content(cls, value: str) -> str:
        stripped = value.strip()
        if len(stripped) < 40:
            raise ValueError("content must contain at least 40 non-whitespace characters")
        return stripped

    @field_validator("tags")
    @classmethod
    def _clean_tags(cls, values: list[str]) -> list[str]:
        cleaned: list[str] = []
        for value in values:
            name = value.strip()
            if name and name.lower() not in {item.lower() for item in cleaned}:
                cleaned.append(name)
        return cleaned


class AiStatusResponse(CamelModel):
    """Safe readiness metadata. Never contains the API key."""

    configured: bool
    model: str
    features: list[str] = Field(default_factory=list)


class AiMetadataResponse(CamelModel):
    title: str
    subtitle: str
    excerpt: str
    seo_description: str
    tags: list[str] = Field(default_factory=list)
    category: str | None = None
    reading_level: ReadingLevel = "intermediate"
    reading_time_minutes: int | None = Field(default=None, ge=1, le=180)
    model: str
    provider: str = "gemini"
