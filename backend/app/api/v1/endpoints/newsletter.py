"""Public newsletter subscription endpoints.

No authentication is required: the newsletter form is available to signed-out
visitors. The email is normalised server-side, duplicates are a success, and an
unsubscribe keeps the row (inactive) so re-subscribing is a state change.
"""

from __future__ import annotations

from fastapi import APIRouter, status

from app.api.dependencies import CommunicationServiceDep
from app.api.v1.endpoints.docs import VALIDATION
from app.schemas.communication import (
    NewsletterSubscribeRequest,
    NewsletterSubscribeResponse,
    NewsletterUnsubscribeRequest,
    NewsletterUnsubscribeResponse,
)

router = APIRouter(tags=["Newsletter"])


@router.post(
    "/newsletter/subscribe",
    response_model=NewsletterSubscribeResponse,
    status_code=status.HTTP_200_OK,
    summary="Subscribe to the newsletter",
    description=(
        "Adds an email address to the dispatch list. **Idempotent:** subscribing "
        "an already-active address returns `alreadySubscribed: true` instead of "
        "creating a duplicate or an error. A previously unsubscribed address is "
        "reactivated. Public endpoint."
    ),
    responses={
        200: {"description": "The address is subscribed."},
        422: VALIDATION,
    },
)
def subscribe(
    payload: NewsletterSubscribeRequest,
    communication_service: CommunicationServiceDep,
) -> NewsletterSubscribeResponse:
    return communication_service.subscribe(payload)


@router.post(
    "/newsletter/unsubscribe",
    response_model=NewsletterUnsubscribeResponse,
    status_code=status.HTTP_200_OK,
    summary="Unsubscribe from the newsletter",
    description=(
        "Marks an address inactive. **Idempotent and non-enumerating:** an "
        "unknown or already-inactive address receives the same success shape with "
        "`wasSubscribed: false`. Public endpoint."
    ),
    responses={
        200: {"description": "The address is no longer subscribed."},
        422: VALIDATION,
    },
)
def unsubscribe(
    payload: NewsletterUnsubscribeRequest,
    communication_service: CommunicationServiceDep,
) -> NewsletterUnsubscribeResponse:
    return communication_service.unsubscribe(payload)
