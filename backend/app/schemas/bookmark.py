"""Bookmark contracts.

Bookmarking is idempotent: a repeated POST returns the same `bookmarked: true`
payload rather than a 409, so an optimistic UI can retry safely.
"""

from __future__ import annotations

import uuid

from pydantic import Field

from app.schemas.base import CamelModel


class BookmarkResponse(CamelModel):
    message: str = Field(..., examples=["Article bookmarked successfully"])
    bookmarked: bool = Field(..., description="True after a bookmark, False after a removal.")
    article_id: uuid.UUID


class BookmarkDeleteResponse(CamelModel):
    message: str = Field(..., examples=["Bookmark removed"])
    bookmarked: bool = False
    article_id: uuid.UUID
