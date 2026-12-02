"""Topic discovery and persistent interest preferences.

Topics are curated and seeded by the migration; there is no create/update
endpoint. The React onboarding screen identifies interests by slug, so the
preference payload accepts `topicSlugs` as well as `topicIds`.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter

from app.api.dependencies import CurrentUser, OptionalUser, TopicServiceDep
from app.api.v1.endpoints.docs import AUTH_REQUIRED, NOT_FOUND, VALIDATION
from app.schemas.topic import (
    TopicFollowResponse,
    TopicListResponse,
    TopicPreferencesRequest,
)

router = APIRouter(tags=["Topics"])


@router.get(
    "/topics",
    response_model=TopicListResponse,
    summary="List available topics",
    description=(
        "The curated topic catalogue, alphabetical. Public: anonymous callers "
        "receive `followedAt: null`; an authenticated caller sees when they "
        "followed each topic."
    ),
    responses={200: {"description": "All topics."}},
)
def list_topics(
    topic_service: TopicServiceDep,
    current_user: OptionalUser,
) -> TopicListResponse:
    items = topic_service.list_topics(current_user)
    return TopicListResponse(items=items, total=len(items))


@router.get(
    "/users/me/topics",
    response_model=TopicListResponse,
    summary="List my followed topics",
    description="The topics the caller currently follows, alphabetical.",
    responses={200: {"description": "The caller's topics."}, 401: AUTH_REQUIRED},
)
def list_my_topics(
    current_user: CurrentUser,
    topic_service: TopicServiceDep,
) -> TopicListResponse:
    items = topic_service.user_topics(current_user)
    return TopicListResponse(items=items, total=len(items))


@router.put(
    "/users/me/topics",
    response_model=TopicListResponse,
    summary="Replace my topic preferences",
    description=(
        "Replaces the caller's selection atomically: the previous rows are "
        "deleted and the new ones inserted in one transaction, so a rejected "
        "payload leaves the old selection intact.\n\n"
        "Send `topicSlugs` (what the onboarding screen uses), `topicIds`, or "
        "both — they are merged and de-duplicated. Unknown identifiers are "
        "rejected with 422 `UNKNOWN_TOPICS` rather than silently dropped. An "
        "empty selection clears every followed topic."
    ),
    responses={
        200: {"description": "The caller's topics after the replacement."},
        401: AUTH_REQUIRED,
        422: VALIDATION,
    },
)
def replace_my_topics(
    payload: TopicPreferencesRequest,
    current_user: CurrentUser,
    topic_service: TopicServiceDep,
) -> TopicListResponse:
    items = topic_service.replace(payload, current_user)
    return TopicListResponse(items=items, total=len(items))


@router.post(
    "/users/me/topics/{topic_id}",
    response_model=TopicFollowResponse,
    summary="Follow one topic",
    description=(
        "Follows a topic. Idempotent: following an already-followed topic "
        "returns `following: true` with the unchanged count."
    ),
    responses={
        200: {"description": "Follow state and the caller's topic count."},
        401: AUTH_REQUIRED,
        404: NOT_FOUND,
        422: VALIDATION,
    },
)
def follow_topic(
    topic_id: uuid.UUID,
    current_user: CurrentUser,
    topic_service: TopicServiceDep,
) -> TopicFollowResponse:
    followed_id, following, count = topic_service.follow(topic_id, current_user)
    return TopicFollowResponse(
        topic_id=followed_id, following=following, followed_topics_count=count
    )


@router.delete(
    "/users/me/topics/{topic_id}",
    response_model=TopicFollowResponse,
    summary="Unfollow one topic",
    description="Removes the caller's follow. Idempotent and safe to repeat.",
    responses={
        200: {"description": "Follow state and the caller's topic count."},
        401: AUTH_REQUIRED,
        404: NOT_FOUND,
        422: VALIDATION,
    },
)
def unfollow_topic(
    topic_id: uuid.UUID,
    current_user: CurrentUser,
    topic_service: TopicServiceDep,
) -> TopicFollowResponse:
    followed_id, following, count = topic_service.unfollow(topic_id, current_user)
    return TopicFollowResponse(
        topic_id=followed_id, following=following, followed_topics_count=count
    )
