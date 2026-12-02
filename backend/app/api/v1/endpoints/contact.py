"""Editorial contact form.

The submission is persisted first; notification and acknowledgement emails are
best-effort afterwards. The returned `ticketId` is the persisted row's
human-readable reference, so support can find the message.
"""

from __future__ import annotations

from fastapi import APIRouter, status

from app.api.dependencies import CommunicationServiceDep
from app.api.v1.endpoints.docs import VALIDATION
from app.schemas.communication import ContactRequest, ContactResponse

router = APIRouter(tags=["Contact"])


@router.post(
    "/contact",
    response_model=ContactResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit an editorial inquiry",
    description=(
        "Stores a message for the editorial desk and returns its reference "
        "(`ticketId`). The message is committed before any email is sent, so a "
        "mail adapter failure never discards a submission. Public endpoint."
    ),
    responses={
        201: {"description": "The inquiry was stored."},
        422: VALIDATION,
    },
)
def submit_contact(
    payload: ContactRequest,
    communication_service: CommunicationServiceDep,
) -> ContactResponse:
    return communication_service.submit_contact(payload)
