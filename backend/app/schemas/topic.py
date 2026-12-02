"""Topic and topic-preference contracts.

The React app identifies onboarding interests by **slug** (`python`,
`system-design`, ...), so `PUT /users/me/topics` accepts either `topicIds`
(UUIDs) or `topicSlugs` — at least one, never unknown values.
"""

from __future__ import annotations

import uuid

from pydantic import Field, model_validator

from app.schemas.base import CamelModel


class TopicResponse(CamelModel):
    id: uuid.UUID
    slug: str
    name: str
    description: str = ""
    followed_at: str | None = Field(
        default=None, description="ISO timestamp when the current user followed it, if any."
    )


class TopicListResponse(CamelModel):
    items: list[TopicResponse]
    total: int


class TopicPreferencesRequest(CamelModel):
    """Replace the caller's topics. Both selectors may be sent; they are merged."""

    model_config = CamelModel.model_config | {"extra": "forbid"}  # type: ignore[assignment]

    topic_ids: list[uuid.UUID] | None = Field(
        default=None, max_length=100, description="Topic UUIDs."
    )
    topic_slugs: list[str] | None = Field(
        default=None, max_length=100, description="Topic slugs (the frontend's identifier)."
    )

    @model_validator(mode="after")
    def _require_a_selector(self) -> "TopicPreferencesRequest":
        if self.topic_ids is None and self.topic_slugs is None:
            raise ValueError("provide topicIds or topicSlugs")
        return self


class TopicFollowResponse(CamelModel):
    topic_id: uuid.UUID
    following: bool
    followed_topics_count: int = Field(..., ge=0)
