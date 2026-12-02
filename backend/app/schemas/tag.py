"""Tag contracts."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import Field, field_validator, model_validator

from app.schemas.base import CamelModel


class TagCreate(CamelModel):
    model_config = CamelModel.model_config | {"extra": "forbid"}  # type: ignore[assignment]

    name: str = Field(..., min_length=1, max_length=100, examples=["Speculative Decoding"])
    slug: str | None = Field(
        default=None, max_length=150, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
    )

    @field_validator("name")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()


class TagUpdate(CamelModel):
    model_config = CamelModel.model_config | {"extra": "forbid"}  # type: ignore[assignment]

    name: str | None = Field(default=None, min_length=1, max_length=100)
    slug: str | None = Field(
        default=None, max_length=150, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
    )

    @model_validator(mode="after")
    def _reject_empty(self) -> "TagUpdate":
        if not self.model_fields_set:
            raise ValueError("provide at least one field to update")
        return self


class TagResponse(CamelModel):
    id: uuid.UUID
    slug: str
    name: str
    article_count: int = 0
    created_at: datetime | None = None


class TagListResponse(CamelModel):
    items: list[TagResponse]
    total: int
