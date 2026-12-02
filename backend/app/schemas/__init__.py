"""Pydantic v2 request/response contracts."""

from app.schemas.auth import LoginRequest, TokenResponse
from app.schemas.common import DeleteResponse, ErrorDetail, ErrorResponse, MessageResponse
from app.schemas.health import HealthResponse, ReadinessResponse
from app.schemas.post import PostCreate, PostResponse, PostUpdate
from app.schemas.user import UserCreate, UserResponse

__all__ = [
    "DeleteResponse",
    "ErrorDetail",
    "ErrorResponse",
    "HealthResponse",
    "LoginRequest",
    "MessageResponse",
    "PostCreate",
    "PostResponse",
    "PostUpdate",
    "ReadinessResponse",
    "TokenResponse",
    "UserCreate",
    "UserResponse",
]
