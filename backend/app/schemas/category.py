"""Category contracts."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import Field, field_validator, model_validator

from app.schemas.base import CamelModel


class CategoryCreate(CamelModel):
    model_config = CamelModel.model_config | {"extra": "forbid"}  # type: ignore[assignment]

    name: str = Field(..., min_length=2, max_length=120, examples=["Artificial Intelligence"])
    slug: str | None = Field(
        default=None, max_length=150, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
    )
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("name")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()


class CategoryUpdate(CamelModel):
    model_config = CamelModel.model_config | {"extra": "forbid"}  # type: ignore[assignment]

    name: str | None = Field(default=None, min_length=2, max_length=120)
    slug: str | None = Field(
        default=None, max_length=150, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
    )
    description: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _reject_empty(self) -> "CategoryUpdate":
        if not self.model_fields_set:
            raise ValueError("provide at least one field to update")
        return self


class CategoryResponse(CamelModel):
    id: uuid.UUID
    slug: str
    name: str
    short_name: str = ""
    description: str = ""
    article_count: int = 0
    tone: str
    #: No curated tag list exists yet; an empty array keeps the UI contract valid.
    featured_tags: list[str] = Field(default_factory=list)
    created_at: datetime | None = None


class CategoryListResponse(CamelModel):
    items: list[CategoryResponse]
    total: int
