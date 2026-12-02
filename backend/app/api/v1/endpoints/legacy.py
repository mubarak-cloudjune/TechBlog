"""Compatibility aliases for the pre-refactor API.

The original backend exposed `POST /register` and `POST /login`. Those paths are
kept, hidden from the OpenAPI schema, and delegate to exactly the same services as
`/api/v1/auth/register` and `/api/v1/auth/login`. They can be removed once no
client depends on them.
"""

from __future__ import annotations

from fastapi import APIRouter, status

from app.api.dependencies import AuthServiceDep
from app.schemas.auth import LoginRequest, TokenResponse
from app.schemas.user import UserCreate, UserResponse

router = APIRouter(tags=["Legacy"], include_in_schema=False)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    deprecated=True,
)
def legacy_register(payload: UserCreate, auth_service: AuthServiceDep) -> UserResponse:
    return UserResponse.model_validate(auth_service.register_legacy(payload))


@router.post("/login", response_model=TokenResponse, deprecated=True)
def legacy_login(payload: LoginRequest, auth_service: AuthServiceDep) -> TokenResponse:
    return auth_service.login_legacy(payload)
