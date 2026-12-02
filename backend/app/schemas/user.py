"""User schemas.

The profile contract is camelCase (`emailVerified`, `joinedAt`, ...) because the
React app consumes those names directly. Bounds mirror the database columns so
oversized input fails validation with a 422 instead of a database error and a 500.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import EmailStr, Field, computed_field, field_validator

from app.schemas.base import CamelModel


def build_initials(name: str) -> str:
    """`Sameen` -> `S`, `Elena Lin` -> `EL` (the UI avatar text)."""
    parts = [part for part in name.split() if part]
    initials = "".join(part[0].upper() for part in parts[:2])
    return initials or "AJ"


class UserProfile(CamelModel):
    """Public user representation.

    Password material, token hashes and internal flags that are not part of the
    published contract are never included here.
    """

    id: uuid.UUID = Field(..., examples=["3f1b2c4d-5e6f-4a7b-8c9d-0e1f2a3b4c5d"])
    name: str = Field(..., examples=["Sameen"])
    username: str | None = Field(default=None, examples=["sameen"])
    email: str = Field(..., examples=["sameen@example.com"])
    bio: str | None = Field(default=None, examples=[None])
    role: str = Field(default="reader", examples=["reader"])
    email_verified: bool = Field(default=False, examples=[False])
    joined_at: datetime = Field(..., examples=["2026-12-01T12:00:00Z"])
    # Phase 5 owns newsletter subscriptions; until then the profile reports the
    # neutral default so the existing UI contract stays satisfied.
    newsletter_subscribed: bool = False

    @computed_field  # type: ignore[prop-decorator]
    @property
    def initials(self) -> str:
        return build_initials(self.name)


class UserUpdateRequest(CamelModel):
    """Editable profile fields.

    `extra="forbid"` is the guard that keeps `role`, `emailVerified`, `id` and
    friends out of reach: sending them is a 422, not a silent privilege change.
    """

    model_config = CamelModel.model_config | {"extra": "forbid"}  # type: ignore[assignment]

    name: str | None = Field(default=None, min_length=2, max_length=120, examples=["Sameen"])
    username: str | None = Field(
        default=None,
        min_length=3,
        max_length=50,
        pattern=r"^[A-Za-z0-9_]+$",
        examples=["sameen"],
        description="Optional public handle. Letters, digits and underscores only.",
    )
    bio: str | None = Field(default=None, max_length=500, examples=["Reader of distributed systems."])

    @field_validator("name", "username", "bio")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        return value.strip() if isinstance(value, str) else value


class SessionResponse(CamelModel):
    """One signed-in device. The token (and its hash) is never exposed."""

    id: uuid.UUID
    created_at: datetime
    last_used_at: datetime | None = None
    expires_at: datetime
    user_agent: str | None = Field(default=None, examples=["Mozilla/5.0 (Macintosh)"])


class SessionListResponse(CamelModel):
    sessions: list[SessionResponse]


# --- Legacy (pre-Phase-2) contracts, still served for older clients -------------


class UserCreate(CamelModel):
    username: str = Field(
        ...,
        min_length=3,
        max_length=50,
        examples=["elena_lin"],
        description="Unique display handle (3-50 characters).",
    )
    email: EmailStr = Field(..., max_length=255, examples=["elena@aetherjournal.dev"])
    password: str = Field(
        ...,
        min_length=8,
        max_length=128,
        examples=["correct-horse-battery-9"],
        description="Plaintext password; hashed with Argon2 before storage.",
    )


class UserResponse(CamelModel):
    """Record returned by the legacy `/auth/register` endpoint."""

    id: uuid.UUID
    name: str
    username: str | None = None
    email: str
