"""Article contracts, including strict validation of the JSONB `sections` body.

The section structure is the frontend's `ArticleSection` interface, so the same
shape is validated on the way in and returned unchanged on the way out:

    [{"id": "section-1", "heading": "Introduction", "paragraphs": ["..."]}]

Malformed JSON is rejected with a 422 before it can reach the database.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime
from typing import Literal

from pydantic import Field, field_validator, model_validator

from app.schemas.base import CamelModel

#: Hard ceiling for a single article body (~200 KB of JSON).
MAX_SECTIONS = 100
MAX_SECTION_BYTES = 200_000

SectionId = str


class CodeBlock(CamelModel):
    """Optional fenced code sample inside a section."""

    model_config = CamelModel.model_config | {"extra": "forbid"}  # type: ignore[assignment]

    filename: str = Field(..., min_length=1, max_length=255, examples=["example.py"])
    language: str = Field(..., min_length=1, max_length=50, examples=["python"])
    code: str = Field(..., min_length=1, max_length=20_000, examples=["print('Hello Tech Blog')"])


class ArticleSection(CamelModel):
    """One heading-delimited block of an article.

    `codeBlock` is camelCase in the stored JSON because that is the contract the
    React renderer consumes; `populate_by_name` accepts either spelling on input.
    """

    model_config = CamelModel.model_config | {"extra": "forbid"}  # type: ignore[assignment]

    id: SectionId = Field(
        ...,
        min_length=1,
        max_length=100,
        pattern=r"^[a-z0-9][a-z0-9-]*$",
        examples=["section-1"],
        description="Anchor id, lowercase letters, digits and hyphens.",
    )
    heading: str = Field(..., min_length=1, max_length=300, examples=["Introduction"])
    paragraphs: list[str] = Field(
        default_factory=list,
        max_length=200,
        examples=[["First paragraph.", "Second paragraph."]],
    )
    callout: str | None = Field(default=None, max_length=2000, examples=["An important point."])
    code_block: CodeBlock | None = None

    @field_validator("paragraphs")
    @classmethod
    def _validate_paragraphs(cls, values: list[str]) -> list[str]:
        for index, paragraph in enumerate(values):
            if not isinstance(paragraph, str) or not paragraph.strip():
                raise ValueError(f"paragraph {index} must be a non-empty string")
            if len(paragraph) > 20_000:
                raise ValueError(f"paragraph {index} exceeds 20000 characters")
        return values


def validate_sections(sections: list[ArticleSection]) -> list[ArticleSection]:
    """Shared structural rules for create and update payloads."""
    if not sections:
        raise ValueError("at least one section is required")
    if len(sections) > MAX_SECTIONS:
        raise ValueError(f"an article may have at most {MAX_SECTIONS} sections")

    identifiers = [section.id for section in sections]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("section ids must be unique")

    payload = json.dumps(
        [section.model_dump(by_alias=True) for section in sections],
        default=str,
    )
    if len(payload.encode("utf-8")) > MAX_SECTION_BYTES:
        raise ValueError("article content is too large (max 200 KB)")

    return sections


class ArticleCreate(CamelModel):
    """Draft creation payload.

    `status` may only be `draft` or `in_review`: publishing goes through the
    dedicated workflow endpoints so the editorial gate cannot be bypassed.
    """

    model_config = CamelModel.model_config | {"extra": "forbid"}  # type: ignore[assignment]

    title: str = Field(..., min_length=2, max_length=250, examples=["Speculative Decoding at Scale"])
    subtitle: str | None = Field(default=None, max_length=300)
    excerpt: str | None = Field(default=None, max_length=2000)
    category: str = Field(
        ...,
        min_length=1,
        max_length=150,
        examples=["artificial-intelligence"],
        description="Category slug. The category must already exist.",
    )
    slug: str | None = Field(
        default=None,
        max_length=200,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
        description="Optional explicit slug; derived from the title when omitted.",
    )
    sections: list[ArticleSection] = Field(..., min_length=1)
    tags: list[str] = Field(
        default_factory=list,
        max_length=20,
        description="Tag names or slugs that already exist.",
    )
    cover_illustration: str | None = Field(default=None, max_length=100)
    status: Literal["draft", "in_review"] = "draft"
    reading_time_minutes: int | None = Field(default=None, ge=1, le=180)
    is_featured: bool | None = Field(
        default=None, description="Editorial only; authors cannot feature their own work."
    )
    author_id: uuid.UUID | None = Field(
        default=None,
        description="Editorial only: publish on behalf of another author profile.",
    )

    @field_validator("sections")
    @classmethod
    def _sections(cls, value: list[ArticleSection]) -> list[ArticleSection]:
        return validate_sections(value)

    @field_validator("tags")
    @classmethod
    def _normalise_tags(cls, values: list[str]) -> list[str]:
        cleaned: list[str] = []
        for value in values:
            name = value.strip()
            if not name:
                raise ValueError("tag names cannot be blank")
            if name.lower() not in {item.lower() for item in cleaned}:
                cleaned.append(name)
        return cleaned


class ArticleUpdate(CamelModel):
    """Partial update. `status` and `authorId` are intentionally absent.

    Sending them fails validation (422) rather than being silently ignored, so a
    client can never believe it changed the workflow state.
    """

    model_config = CamelModel.model_config | {"extra": "forbid"}  # type: ignore[assignment]

    title: str | None = Field(default=None, min_length=2, max_length=250)
    subtitle: str | None = Field(default=None, max_length=300)
    excerpt: str | None = Field(default=None, max_length=2000)
    category: str | None = Field(default=None, min_length=1, max_length=150)
    slug: str | None = Field(
        default=None, max_length=200, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
    )
    sections: list[ArticleSection] | None = None
    tags: list[str] | None = Field(default=None, max_length=20)
    cover_illustration: str | None = Field(default=None, max_length=100)
    reading_time_minutes: int | None = Field(default=None, ge=1, le=180)
    is_featured: bool | None = None

    @field_validator("sections")
    @classmethod
    def _sections(cls, value: list[ArticleSection] | None) -> list[ArticleSection] | None:
        return validate_sections(value) if value is not None else None

    @field_validator("tags")
    @classmethod
    def _normalise_tags(cls, values: list[str] | None) -> list[str] | None:
        if values is None:
            return None
        cleaned: list[str] = []
        for value in values:
            name = value.strip()
            if not name:
                raise ValueError("tag names cannot be blank")
            if name.lower() not in {item.lower() for item in cleaned}:
                cleaned.append(name)
        return cleaned

    @model_validator(mode="after")
    def _reject_empty(self) -> "ArticleUpdate":
        if not self.model_fields_set:
            raise ValueError("provide at least one field to update")
        return self


class ArticleAuthor(CamelModel):
    """Minimal author block embedded in an article response."""

    id: uuid.UUID
    slug: str
    name: str
    initials: str
    role: str
    avatar_url: str | None = None


class ArticleResponse(CamelModel):
    """The frontend `Article` contract, plus editorial metadata.

    Server-only values (`sections` JSON, counts) are returned as structured JSON,
    never as an escaped string. `trendingDelta` is intentionally `null`: Phase 3
    has no historical snapshot to compare against, and inventing one would be
    fabricating engagement data.
    """

    id: uuid.UUID
    slug: str
    title: str
    subtitle: str = ""
    excerpt: str = ""
    category: str = Field(..., description="Category slug.")
    category_id: uuid.UUID
    category_label: str
    tone: str
    tags: list[str] = Field(default_factory=list, description="Tag display names.")
    tag_slugs: list[str] = Field(default_factory=list)
    author_id: uuid.UUID
    author: ArticleAuthor | None = None
    status: str
    published_at: datetime | None = None
    reading_time_minutes: int = 0
    views_count: int = 0
    likes_count: int = 0
    featured: bool = False
    trending_rank: int | None = None
    trending_delta: str | None = None
    cover_illustration: str
    sections: list[ArticleSection] = Field(default_factory=list)
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ArticleListResponse(CamelModel):
    items: list[ArticleResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class ArticleDeleteResponse(CamelModel):
    """Published work is archived, not destroyed; drafts are removed outright."""

    id: uuid.UUID
    archived: bool
    status: str | None = None
    message: str
