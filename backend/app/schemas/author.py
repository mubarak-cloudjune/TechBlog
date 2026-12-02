"""Author contracts.

Public author payloads never include account data (email, role of the login
account, password hash, tokens). `followersCount` is 0 until a later phase adds
following; it is not synthesised.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.base import CamelModel

_STRICT = ConfigDict(extra="forbid", populate_by_name=True)


class AuthorSocials(BaseModel):
    """The three links the author profile screen renders."""

    model_config = _STRICT

    github: str | None = Field(default=None, max_length=300)
    twitter: str | None = Field(default=None, max_length=300)
    website: str | None = Field(default=None, max_length=300)

    @field_validator("github", "twitter", "website")
    @classmethod
    def _https_only(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return None
        if not value.startswith(("http://", "https://")):
            raise ValueError("social links must start with http:// or https://")
        return value

    def as_dict(self) -> dict[str, str]:
        return {key: value for key, value in self.model_dump().items() if value}


class AuthorCreate(CamelModel):
    model_config = CamelModel.model_config | {"extra": "forbid"}  # type: ignore[assignment]

    name: str = Field(..., min_length=2, max_length=120, examples=["Sameen Shaw"])
    slug: str | None = Field(
        default=None,
        max_length=150,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
        description="Derived from the name when omitted.",
    )
    role: str = Field(default="Contributor", min_length=2, max_length=120)
    affiliation: str | None = Field(default=None, max_length=200)
    bio: str = Field(default="", max_length=5000)
    avatar_url: str | None = Field(default=None, max_length=500)
    initials: str | None = Field(default=None, max_length=10)
    socials: AuthorSocials | None = None
    user_id: uuid.UUID | None = Field(
        default=None,
        description=(
            "Optional account to link. Editors/admins may link any account; an "
            "author-role user may only claim their own."
        ),
    )

    @field_validator("name", "role")
    @classmethod
    def _strip(cls, value: str) -> str:
        return value.strip()


class AuthorUpdate(CamelModel):
    """Profile edits. `userId` is absent: ownership links are immutable here."""

    model_config = CamelModel.model_config | {"extra": "forbid"}  # type: ignore[assignment]

    name: str | None = Field(default=None, min_length=2, max_length=120)
    slug: str | None = Field(
        default=None, max_length=150, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
    )
    role: str | None = Field(default=None, min_length=2, max_length=120)
    affiliation: str | None = Field(default=None, max_length=200)
    bio: str | None = Field(default=None, max_length=5000)
    avatar_url: str | None = Field(default=None, max_length=500)
    initials: str | None = Field(default=None, max_length=10)
    socials: AuthorSocials | None = None

    @model_validator(mode="after")
    def _reject_empty(self) -> "AuthorUpdate":
        if not self.model_fields_set:
            raise ValueError("provide at least one field to update")
        return self


class AuthorResponse(CamelModel):
    id: uuid.UUID
    slug: str
    name: str
    initials: str
    role: str = ""
    affiliation: str = ""
    bio: str = ""
    avatar_url: str | None = None
    tone: str
    articles_count: int = 0
    total_reads: str = "0"
    followers_count: int = 0
    socials: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime | None = None


class AuthorListResponse(CamelModel):
    items: list[AuthorResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class FollowResponse(CamelModel):
    """Result of following/unfollowing an author."""

    author_id: uuid.UUID
    following: bool
    followers_count: int = Field(..., ge=0, description="Derived from `author_followers`.")


class FollowStatusResponse(CamelModel):
    author_id: uuid.UUID
    following: bool = Field(
        ...,
        description="False for anonymous callers; a follow status is only exposed to its owner.",
    )
    followers_count: int = Field(..., ge=0)


class FollowedAuthorListResponse(CamelModel):
    items: list[AuthorResponse]
    total: int
