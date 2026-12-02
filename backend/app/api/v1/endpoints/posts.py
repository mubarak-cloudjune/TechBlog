"""Post endpoints (Phase 1 content model, preserved from the original backend)."""

from __future__ import annotations

from fastapi import APIRouter, status

from app.api.dependencies import CurrentUser, PostServiceDep
from app.schemas.common import DeleteResponse, ErrorResponse
from app.schemas.post import PostCreate, PostResponse, PostUpdate

router = APIRouter(prefix="/posts", tags=["Articles"])

_AUTH_RESPONSES: dict[int | str, dict[str, object]] = {
    401: {
        "model": ErrorResponse,
        "description": "Missing, malformed or expired token.",
    },
    404: {
        "model": ErrorResponse,
        "description": "Post not found, or not owned by the caller.",
        "content": {
            "application/json": {
                "example": {
                    "error": {"code": "RESOURCE_NOT_FOUND", "message": "Post not found"},
                    "message": "Post not found",
                }
            }
        },
    },
}


@router.post(
    "",
    response_model=PostResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a post",
    description=(
        "Creates a post authored by the authenticated user. Requires a bearer token."
    ),
    responses={
        201: {"description": "Post created."},
        401: _AUTH_RESPONSES[401],
        422: {"model": ErrorResponse, "description": "Payload validation failed."},
    },
)
def create_post(
    payload: PostCreate,
    current_user: CurrentUser,
    post_service: PostServiceDep,
) -> PostResponse:
    post = post_service.create(payload, current_user)
    return PostResponse.model_validate(post)


@router.get(
    "",
    response_model=list[PostResponse],
    summary="List posts",
    description="Returns every post. Publicly readable; no authentication required.",
    responses={200: {"description": "A list of posts (empty when none exist)."}},
)
def list_posts(post_service: PostServiceDep) -> list[PostResponse]:
    return [PostResponse.model_validate(post) for post in post_service.list_all()]


@router.get(
    "/{post_id}",
    response_model=PostResponse,
    summary="Get a post by id",
    description="Returns a single post. Publicly readable.",
    responses={
        200: {"description": "The requested post."},
        404: _AUTH_RESPONSES[404],
        422: {"model": ErrorResponse, "description": "`post_id` is not an integer."},
    },
)
def get_post(post_id: int, post_service: PostServiceDep) -> PostResponse:
    return PostResponse.model_validate(post_service.get(post_id))


@router.put(
    "/{post_id}",
    response_model=PostResponse,
    summary="Update a post",
    description=(
        "Partially updates a post owned by the authenticated user. Only the fields "
        "present in the request body are changed; omitted fields keep their value."
    ),
    responses={
        200: {"description": "The updated post."},
        401: _AUTH_RESPONSES[401],
        404: _AUTH_RESPONSES[404],
        422: {"model": ErrorResponse, "description": "Payload validation failed."},
    },
)
def update_post(
    post_id: int,
    payload: PostUpdate,
    current_user: CurrentUser,
    post_service: PostServiceDep,
) -> PostResponse:
    post = post_service.update(post_id, payload, current_user)
    return PostResponse.model_validate(post)


@router.delete(
    "/{post_id}",
    response_model=DeleteResponse,
    summary="Delete a post",
    description="Deletes a post owned by the authenticated user.",
    responses={
        200: {"description": "Post deleted."},
        401: _AUTH_RESPONSES[401],
        404: _AUTH_RESPONSES[404],
    },
)
def delete_post(
    post_id: int,
    current_user: CurrentUser,
    post_service: PostServiceDep,
) -> DeleteResponse:
    deleted_id = post_service.delete(post_id, current_user)
    return DeleteResponse(message="Post deleted successfully", post_id=deleted_id)
