"""Like contracts.

`likesCount` always comes from the database; the like endpoints recompute it
from the `likes` table in the same transaction as the insert/delete.
"""

from __future__ import annotations

import uuid

from pydantic import Field

from app.schemas.base import CamelModel


class LikeResponse(CamelModel):
    article_id: uuid.UUID
    liked: bool
    likes_count: int = Field(..., ge=0, description="Authoritative count after the change.")


class LikeStatusResponse(CamelModel):
    article_id: uuid.UUID
    liked: bool = Field(
        ...,
        description="False for anonymous callers; a like status is only exposed to its owner.",
    )
    likes_count: int = Field(..., ge=0, description="Total likes, public for every caller.")
