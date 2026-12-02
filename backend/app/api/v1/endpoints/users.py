"""User and session management endpoints (self-service only).

Every route acts on the caller's own account. The user id always comes from the
signed access token — never from the path or body — and session ids are checked
for ownership before anything is changed.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Path, status

from app.api.dependencies import CurrentUser, UserServiceDep
from app.schemas.common import ErrorResponse, MessageResponse
from app.schemas.user import (
    SessionListResponse,
    SessionResponse,
    UserProfile,
    UserUpdateRequest,
)

router = APIRouter(tags=["Users"])
sessions_router = APIRouter(prefix="/users/me/sessions", tags=["Sessions"])

_ERR_401 = {
    "model": ErrorResponse,
    "description": "Missing or expired session.",
    "content": {
        "application/json": {
            "example": {
                "error": {"code": "UNAUTHORIZED", "message": "Not authenticated"},
                "message": "Not authenticated",
            }
        }
    },
}

_ERR_404_SESSION = {
    "model": ErrorResponse,
    "description": "No such session for this caller.",
    "content": {
        "application/json": {
            "example": {
                "error": {"code": "RESOURCE_NOT_FOUND", "message": "Session not found"},
                "message": "Session not found",
            }
        }
    },
}


@router.get(
    "/users/me",
    response_model=UserProfile,
    summary="Get my profile",
    description=(
        "Returns the authenticated reader's profile. Equivalent to "
        "`GET /api/v1/auth/me`; provided so profile management lives under "
        "`/users`."
    ),
    responses={200: {"description": "The current profile."}, 401: _ERR_401},
)
def read_my_profile(current_user: CurrentUser) -> UserProfile:
    return UserProfile.model_validate(current_user)


@router.patch(
    "/users/me",
    response_model=UserProfile,
    summary="Update my profile",
    description=(
        "Updates `name`, `username` and/or `bio`. Only the fields present in the "
        "body are changed.\n\n"
        "Protected attributes (`role`, `emailVerified`, `isActive`, `id`, `email`) "
        "are rejected with 422 rather than silently ignored, so a client cannot "
        "believe it changed something it did not. Usernames stay unique."
    ),
    responses={
        200: {"description": "The updated profile."},
        401: _ERR_401,
        409: {
            "model": ErrorResponse,
            "description": "Username already taken.",
            "content": {
                "application/json": {
                    "example": {
                        "error": {"code": "USERNAME_TAKEN", "message": "Username already exists"},
                        "message": "Username already exists",
                    }
                }
            },
        },
        422: {"model": ErrorResponse, "description": "Validation failed, or a protected field was sent."},
    },
)
def update_my_profile(
    payload: UserUpdateRequest,
    current_user: CurrentUser,
    user_service: UserServiceDep,
) -> UserProfile:
    updated = user_service.update_profile(current_user, payload)
    return UserProfile.model_validate(updated)


@sessions_router.get(
    "",
    response_model=SessionListResponse,
    summary="List my active sessions",
    description=(
        "Lists the caller's unexpired, unrevoked refresh sessions (one per signed-in "
        "device). Only metadata is returned — never a token or a token hash."
    ),
    responses={200: {"description": "Active sessions, newest first."}, 401: _ERR_401},
)
def list_my_sessions(
    current_user: CurrentUser, user_service: UserServiceDep
) -> SessionListResponse:
    sessions = user_service.list_sessions(current_user)
    return SessionListResponse(
        sessions=[SessionResponse.model_validate(session) for session in sessions]
    )


@sessions_router.delete(
    "/{session_id}",
    response_model=MessageResponse,
    summary="Revoke one of my sessions",
    description=(
        "Revokes a single session by id. A session belonging to another account is "
        "reported as 404, which keeps the endpoint from confirming that an unknown "
        "id exists. Revoking an already-revoked session is a no-op."
    ),
    responses={
        200: {"description": "Session revoked."},
        401: _ERR_401,
        404: _ERR_404_SESSION,
        422: {"model": ErrorResponse, "description": "`session_id` is not a UUID."},
    },
)
def revoke_my_session(
    current_user: CurrentUser,
    user_service: UserServiceDep,
    session_id: uuid.UUID = Path(..., description="Session id from GET /users/me/sessions."),
) -> MessageResponse:
    user_service.revoke_session(current_user, session_id)
    return MessageResponse(message="Session revoked")
