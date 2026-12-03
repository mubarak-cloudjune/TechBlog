"""Reusable API dependencies: authentication and service providers.

Routers stay thin by depending on services (never on sessions or repositories).

Phase 2 authenticates from the HttpOnly access cookie. The bearer header is still
accepted so scripts, the Phase 1 clients and Swagger's *Authorize* dialog keep
working — bearer requests are not CSRF-exposed, so they are exempt from the CSRF
token check by construction.
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import Depends
from fastapi.security import APIKeyCookie, HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import InvalidTokenError

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError
from app.core.security import ACCESS_TOKEN_TYPE, decode_token
from app.database.dependencies import SessionDep
from app.models.user import User
from app.services.ai_metadata_service import AiMetadataService
from app.services.ai_service import AIService
from app.services.article_ai_service import ArticleAiService
from app.services.admin_service import AdminService
from app.services.article_service import ArticleService
from app.services.auth_service import AuthService
from app.services.author_service import AuthorService
from app.services.category_service import CategoryService
from app.services.communication_service import CommunicationService
from app.services.follow_service import FollowService
from app.services.health_service import HealthService
from app.services.post_service import PostService
from app.services.reader_service import ReaderService
from app.services.recommendation_service import RecommendationService
from app.services.tag_service import TagService
from app.services.topic_service import TopicService
from app.services.user_service import UserService
from app.services.verification_service import VerificationService

settings = get_settings()

# HTTPBearer keeps Swagger's "Authorize" dialog usable: it asks for the raw
# token instead of posting an OAuth2 form to a JSON login endpoint.
bearer_scheme = HTTPBearer(
    auto_error=False,
    scheme_name="BearerAuth",
    description=(
        "Optional. Paste a JWT access token for scripted clients. Browser "
        "sessions use the HttpOnly `aether_access_token` cookie instead."
    ),
)

# Documents the cookie flow so "Try it out" can send the session cookie.
cookie_scheme = APIKeyCookie(
    name=settings.access_cookie_name,
    auto_error=False,
    scheme_name="AccessTokenCookie",
    description="HttpOnly session cookie set by POST /api/v1/auth/signin.",
)


def _user_from_token(token: str, db: Any) -> User:
    """Validate an access token and return its (active) user."""
    if not token:
        raise AuthenticationError(
            "Not authenticated",
            code="UNAUTHORIZED",
            headers={"WWW-Authenticate": "Cookie"},
        )

    try:
        payload = decode_token(token, expected_type=ACCESS_TOKEN_TYPE)
    except InvalidTokenError:
        raise AuthenticationError(
            "Invalid or expired token",
            code="TOKEN_INVALID",
            headers={"WWW-Authenticate": "Cookie"},
        ) from None

    subject = payload.get("sub")
    if subject is None:
        raise AuthenticationError("Invalid authentication token", code="TOKEN_INVALID")

    try:
        user_id = uuid.UUID(str(subject))
    except (TypeError, ValueError):
        raise AuthenticationError("Invalid authentication token", code="TOKEN_INVALID") from None

    user = db.get(User, user_id)
    if user is None:
        raise AuthenticationError("Invalid authentication token", code="TOKEN_INVALID")
    if not user.is_active:
        raise AuthenticationError("This account has been deactivated.", code="ACCOUNT_INACTIVE")

    return user


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    access_cookie: Annotated[str | None, Depends(cookie_scheme)],
    db: SessionDep,
) -> User:
    """Resolve the authenticated user from the access cookie or a bearer token."""
    token = credentials.credentials if credentials and credentials.credentials else access_cookie
    if not token:
        raise AuthenticationError(
            "Not authenticated",
            code="UNAUTHORIZED",
            headers={"WWW-Authenticate": "Cookie"},
        )
    return _user_from_token(token, db)


def get_optional_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    access_cookie: Annotated[str | None, Depends(cookie_scheme)],
    db: SessionDep,
) -> User | None:
    """Anonymous-friendly variant used by public discovery endpoints.

    An absent token means *anonymous*; a present but invalid token raises 401 so
    a stale session never silently downgrades an editor to a reader.
    """
    token = credentials.credentials if credentials and credentials.credentials else access_cookie
    if not token:
        return None
    return _user_from_token(token, db)


CurrentUser = Annotated[User, Depends(get_current_user)]
OptionalUser = Annotated[User | None, Depends(get_optional_current_user)]


def get_user_service(db: SessionDep) -> UserService:
    return UserService(db)


def get_auth_service(db: SessionDep) -> AuthService:
    return AuthService(db)


def get_verification_service(db: SessionDep) -> VerificationService:
    return VerificationService(db)


def get_post_service(db: SessionDep) -> PostService:
    return PostService(db)


def get_health_service(db: SessionDep) -> HealthService:
    return HealthService(db)


def get_article_service(db: SessionDep) -> ArticleService:
    return ArticleService(db)


def get_author_service(db: SessionDep) -> AuthorService:
    return AuthorService(db)


def get_category_service(db: SessionDep) -> CategoryService:
    return CategoryService(db)


def get_tag_service(db: SessionDep) -> TagService:
    return TagService(db)


def get_reader_service(db: SessionDep) -> ReaderService:
    return ReaderService(db)


def get_recommendation_service(db: SessionDep) -> RecommendationService:
    return RecommendationService(db)


def get_admin_service(db: SessionDep) -> AdminService:
    return AdminService(db)


def get_ai_metadata_service(db: SessionDep) -> AiMetadataService:
    return AiMetadataService(db)


def get_ai_service() -> AIService:
    return AIService()


def get_article_ai_service(db: SessionDep) -> ArticleAiService:
    return ArticleAiService(db)


def get_topic_service(db: SessionDep) -> TopicService:
    return TopicService(db)


def get_follow_service(db: SessionDep) -> FollowService:
    return FollowService(db)


def get_communication_service(db: SessionDep) -> CommunicationService:
    return CommunicationService(db)


UserServiceDep = Annotated[UserService, Depends(get_user_service)]
AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
VerificationServiceDep = Annotated[VerificationService, Depends(get_verification_service)]
PostServiceDep = Annotated[PostService, Depends(get_post_service)]
HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]
ArticleServiceDep = Annotated[ArticleService, Depends(get_article_service)]
AuthorServiceDep = Annotated[AuthorService, Depends(get_author_service)]
CategoryServiceDep = Annotated[CategoryService, Depends(get_category_service)]
TagServiceDep = Annotated[TagService, Depends(get_tag_service)]
ReaderServiceDep = Annotated[ReaderService, Depends(get_reader_service)]
RecommendationServiceDep = Annotated[
    RecommendationService, Depends(get_recommendation_service)
]
AdminServiceDep = Annotated[AdminService, Depends(get_admin_service)]
AiMetadataServiceDep = Annotated[AiMetadataService, Depends(get_ai_metadata_service)]
AiServiceDep = Annotated[AIService, Depends(get_ai_service)]
ArticleAiServiceDep = Annotated[ArticleAiService, Depends(get_article_ai_service)]
TopicServiceDep = Annotated[TopicService, Depends(get_topic_service)]
FollowServiceDep = Annotated[FollowService, Depends(get_follow_service)]
CommunicationServiceDep = Annotated[
    CommunicationService, Depends(get_communication_service)
]
