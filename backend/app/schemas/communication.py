"""Newsletter and contact contracts.

Both endpoints are public, so they accept no user id and return no account
information. Emails are validated with the same `EmailStr` used by auth.
"""

from __future__ import annotations

from pydantic import EmailStr, Field

from app.schemas.base import CamelModel


class NewsletterSubscribeRequest(CamelModel):
    model_config = CamelModel.model_config | {"extra": "forbid"}  # type: ignore[assignment]

    email: EmailStr = Field(..., max_length=320)


class NewsletterSubscribeResponse(CamelModel):
    email: EmailStr
    subscribed: bool
    already_subscribed: bool = Field(
        ..., description="True when the address was already active before this call."
    )
    message: str


class NewsletterUnsubscribeRequest(CamelModel):
    model_config = CamelModel.model_config | {"extra": "forbid"}  # type: ignore[assignment]

    email: EmailStr = Field(..., max_length=320)


class NewsletterUnsubscribeResponse(CamelModel):
    email: EmailStr
    unsubscribed: bool = Field(
        ..., description="True when the address is no longer subscribed."
    )
    was_subscribed: bool = Field(
        ..., description="False when the address was unknown or already inactive."
    )
    message: str


class ContactRequest(CamelModel):
    model_config = CamelModel.model_config | {"extra": "forbid"}  # type: ignore[assignment]

    name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr = Field(..., max_length=320)
    subject: str = Field(..., min_length=5, max_length=200)
    message: str = Field(..., min_length=20, max_length=5000)


class ContactResponse(CamelModel):
    ticket_id: str
    message: str
    created_at: str
