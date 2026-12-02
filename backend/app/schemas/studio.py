"""Authoring-studio contracts.

The studio is a thin view over the article workflow: it lists the caller's own
articles (or the whole editorial workspace) and exposes whether the account can
write yet. Creating, editing and publishing reuse the existing article
endpoints, so there is exactly one implementation of those rules.
"""

from __future__ import annotations

import uuid

from pydantic import Field

from app.schemas.base import CamelModel


class StudioProfileResponse(CamelModel):
    """What the studio needs to know about the signed-in account."""

    user_id: uuid.UUID
    role: str
    can_write: bool = Field(..., description="True for author/editor/admin.")
    has_author_profile: bool = Field(
        ...,
        description=(
            "Authors need a linked author profile before creating an article. "
            "Editors/admins may publish on behalf of an existing profile instead."
        ),
    )
    author_id: uuid.UUID | None = None
    author_slug: str | None = None
    author_name: str | None = None
