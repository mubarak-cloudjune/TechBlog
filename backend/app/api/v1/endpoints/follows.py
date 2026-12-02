"""Author-following endpoints.

`followersCount` on every author payload is derived from the `author_followers`
records; it is never stored on the author row or accepted from a client.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter

from app.api.dependencies import CurrentUser, FollowServiceDep, OptionalUser
from app.api.v1.endpoints.docs import AUTH_REQUIRED, NOT_FOUND, VALIDATION
from app.schemas.author import (
    FollowedAuthorListResponse,
    FollowResponse,
    FollowStatusResponse,
)

router = APIRouter(tags=["Author Following"])


@router.post(
    "/authors/{author_id}/follow",
    response_model=FollowResponse,
    summary="Follow an author",
    description=(
        "Creates the caller's follow of an author profile and returns the "
        "recomputed follower total. Idempotent: following twice is a no-op. "
        "Unknown author ids are 404."
    ),
    responses={
        200: {
            "description": "Follow state and the author's follower count.",
            "content": {
                "application/json": {
                    "example": {
                        "authorId": "b7f0c1d2-3e4f-4a5b-8c6d-9e0f1a2b3c4d",
                        "following": True,
                        "followersCount": 129,
                    }
                }
            },
        },
        401: AUTH_REQUIRED,
        404: NOT_FOUND,
        422: VALIDATION,
    },
)
def follow_author(
    author_id: uuid.UUID,
    current_user: CurrentUser,
    follow_service: FollowServiceDep,
) -> FollowResponse:
    followed_id, following, count = follow_service.follow(author_id, current_user)
    return FollowResponse(
        author_id=followed_id, following=following, followers_count=count
    )


@router.delete(
    "/authors/{author_id}/follow",
    response_model=FollowResponse,
    summary="Unfollow an author",
    description=(
        "Removes **only the caller's** follow and returns the recomputed total. "
        "Safe to repeat."
    ),
    responses={
        200: {"description": "Follow state and the author's follower count."},
        401: AUTH_REQUIRED,
        404: NOT_FOUND,
        422: VALIDATION,
    },
)
def unfollow_author(
    author_id: uuid.UUID,
    current_user: CurrentUser,
    follow_service: FollowServiceDep,
) -> FollowResponse:
    followed_id, following, count = follow_service.unfollow(author_id, current_user)
    return FollowResponse(
        author_id=followed_id, following=following, followers_count=count
    )


@router.get(
    "/authors/{author_id}/follow-status",
    response_model=FollowStatusResponse,
    summary="Get my follow status for an author",
    description=(
        "Returns the author's public follower count for everyone, and the "
        "caller's own `following` flag only when authenticated (anonymous "
        "callers receive `following: false`)."
    ),
    responses={200: {"description": "Follow state."}, 404: NOT_FOUND, 422: VALIDATION},
)
def get_follow_status(
    author_id: uuid.UUID,
    follow_service: FollowServiceDep,
    current_user: OptionalUser,
) -> FollowStatusResponse:
    followed_id, following, count = follow_service.status(author_id, current_user)
    return FollowStatusResponse(
        author_id=followed_id, following=following, followers_count=count
    )


@router.get(
    "/users/me/followed-authors",
    response_model=FollowedAuthorListResponse,
    summary="List authors I follow",
    description=(
        "Alphabetical list of the caller's followed authors, each with the same "
        "public profile shape as `/authors` (slug, name, initials, role, "
        "affiliation, bio, `articlesCount`, `followersCount`)."
    ),
    responses={200: {"description": "Followed authors."}, 401: AUTH_REQUIRED},
)
def list_followed_authors(
    current_user: CurrentUser,
    follow_service: FollowServiceDep,
) -> FollowedAuthorListResponse:
    items = follow_service.followed_authors(current_user)
    return FollowedAuthorListResponse(items=items, total=len(items))
