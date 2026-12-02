"""Post schemas."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class PostCreate(BaseModel):
    title: str = Field(..., max_length=200, examples=["Designing a Local-First Editor"])
    content: str = Field(..., examples=["Article body in plain text for Phase 1."])
    category: str | None = Field(default=None, max_length=100, examples=["web-development"])
    image_url: str | None = Field(default=None, max_length=500)


class PostUpdate(BaseModel):
    """Partial update payload.

    Every field is optional; services apply only the fields the client actually
    sent (`model_dump(exclude_unset=True)`) so omitted fields keep their value.
    """

    title: str | None = Field(default=None, max_length=200)
    content: str | None = None
    category: str | None = Field(default=None, max_length=100)
    image_url: str | None = Field(default=None, max_length=500)


class PostResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    content: str
    category: str | None
    image_url: str | None
    # Phase 2: post authors are identified by UUID.
    author_id: uuid.UUID
    created_at: datetime
