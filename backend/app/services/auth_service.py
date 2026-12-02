"""Authentication business rules: signup, sign-in, refresh, sessions, logout.

Everything that touches a token lives here, so the routers stay thin and the
cookie handling stays in one place (`app.core.cookies`).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.requests import Request

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError, ConflictError
from app.core.passwords import validate_password
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    verify_password_or_dummy,
)
from app.models.auth_session import AuthSession
from app.models.user import READER_ROLE, User
from app.repositories.auth_session_repository import AuthSessionRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import SigninRequest, SignupRequest, TokenResponse
from app.schemas.user import UserCreate

logger = logging.getLogger("techblog.auth")

INVALID_CREDENTIALS = "Invalid email or password"


@dataclass(frozen=True)
class ClientMetadata:
    """Non-sensitive request context attached to a session."""

    user_agent: str | None
    ip_address: str | None

    @classmethod
    def from_request(cls, request: Request) -> "ClientMetadata":
        user_agent = request.headers.get("user-agent")
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            ip_address = forwarded.split(",")[0].strip()
        else:
            ip_address = request.client.host if request.client else None

        return cls(
            # Truncated so a hostile header cannot bloat the table.
            user_agent=user_agent[:300] if user_agent else None,
            ip_address=ip_address[:45] if ip_address else None,
        )


@dataclass(frozen=True)
class IssuedSession:
    """The result of establishing a session: cookies to set, nothing to leak."""

    user: User
    session: AuthSession
    access_token: str
    refresh_token: str


class AuthService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.sessions = AuthSessionRepository(db)

    # --- Registration -----------------------------------------------------

    def register(self, payload: SignupRequest) -> User:
        """Create a `reader` account. Never grants an elevated role."""
        validate_password(payload.password, email=payload.email)
        return self._create_user(
            name=payload.name.strip(),
            email=payload.email,
            password=payload.password,
            username=None,
        )

    def register_legacy(self, payload: UserCreate) -> User:
        """Pre-Phase-2 registration shape (username instead of display name)."""
        validate_password(payload.password, email=payload.email)
        return self._create_user(
            name=payload.username,
            email=payload.email,
            password=payload.password,
            username=payload.username,
        )

    def _create_user(
        self, *, name: str, email: str, password: str, username: str | None
    ) -> User:
        normalised_email = email.strip().lower()

        if self.users.get_by_email(normalised_email):
            raise ConflictError(
                "An account with this email already exists.", code="EMAIL_TAKEN"
            )
        if username and self.users.get_by_username(username):
            raise ConflictError("Username already exists", code="USERNAME_TAKEN")

        try:
            user = self.users.create(
                name=name,
                email=normalised_email,
                username=username,
                hashed_password=hash_password(password),
                role=READER_ROLE,
                email_verified=False,
            )
            self.db.commit()
        except IntegrityError:
            # Two concurrent registrations can both pass the checks above; the
            # unique constraints are the real guard.
            self.db.rollback()
            logger.info("registration race resolved by unique constraint")
            raise ConflictError(
                "An account with this email already exists.", code="EMAIL_TAKEN"
            ) from None

        return user

    # --- Credentials ------------------------------------------------------

    def authenticate(self, email: str, password: str) -> User:
        """Return the user when the credentials match, otherwise raise 401.

        Unknown email and wrong password produce the same code and message, and
        take the same amount of work (a dummy Argon2 verification).
        """
        user = self.users.get_by_email(email)
        matches = verify_password_or_dummy(
            password, user.hashed_password if user is not None else None
        )

        if user is None or not matches:
            raise AuthenticationError(INVALID_CREDENTIALS, code="INVALID_CREDENTIALS")

        if not user.is_active:
            raise AuthenticationError(
                "This account has been deactivated.", code="ACCOUNT_INACTIVE"
            )

        return user

    # --- Sessions ---------------------------------------------------------

    def issue_session(self, user: User, metadata: ClientMetadata) -> IssuedSession:
        """Create a refresh session and a matching access token."""
        settings = get_settings()

        refresh_token = generate_opaque_token()
        session = self.sessions.create(
            user_id=user.id,
            refresh_token_hash=hash_token(refresh_token),
            expires_at=datetime.now(timezone.utc)
            + timedelta(days=settings.refresh_token_expire_days),
            user_agent=metadata.user_agent,
            ip_address=metadata.ip_address,
        )

        access_token = create_access_token(user.id)
        self.db.commit()

        return IssuedSession(
            user=user,
            session=session,
            access_token=access_token,
            refresh_token=refresh_token,
        )

    def signin(self, payload: SigninRequest, metadata: ClientMetadata) -> IssuedSession:
        user = self.authenticate(payload.email, payload.password)
        return self.issue_session(user, metadata)

    def refresh(self, refresh_token: str | None, metadata: ClientMetadata) -> IssuedSession:
        """Rotate a refresh token and mint a new access token.

        A revoked token being presented means it was stolen or replayed: every
        session for that user is revoked, and the caller is signed out.
        """
        settings = get_settings()

        if not refresh_token:
            raise AuthenticationError(
                "No active session. Please sign in again.", code="SESSION_EXPIRED"
            )

        session = self.sessions.get_by_token_hash(hash_token(refresh_token))
        if session is None:
            raise AuthenticationError(
                "No active session. Please sign in again.", code="SESSION_EXPIRED"
            )

        if session.revoked_at is not None:
            revoked = self.sessions.revoke_all(session.user_id)
            self.db.commit()
            logger.warning(
                "refresh token reuse detected; revoked %s sessions", revoked
            )
            raise AuthenticationError(
                "This session is no longer valid. Please sign in again.",
                code="REFRESH_TOKEN_REUSED",
            )

        if not session.is_active:
            self.sessions.revoke(session)
            self.db.commit()
            raise AuthenticationError(
                "This session has expired. Please sign in again.",
                code="SESSION_EXPIRED",
            )

        user = self.users.get_by_id(session.user_id)
        if user is None or not user.is_active:
            self.sessions.revoke(session)
            self.db.commit()
            raise AuthenticationError(
                "This account is unavailable.", code="ACCOUNT_INACTIVE"
            )

        # Rotation: the presented token is retired before a new one is issued.
        self.sessions.touch(session)
        self.sessions.revoke(session)

        new_refresh_token = generate_opaque_token()
        new_session = self.sessions.create(
            user_id=user.id,
            refresh_token_hash=hash_token(new_refresh_token),
            expires_at=datetime.now(timezone.utc)
            + timedelta(days=settings.refresh_token_expire_days),
            user_agent=metadata.user_agent,
            ip_address=metadata.ip_address,
        )
        access_token = create_access_token(user.id)
        self.db.commit()

        return IssuedSession(
            user=user,
            session=new_session,
            access_token=access_token,
            refresh_token=new_refresh_token,
        )

    def logout(self, refresh_token: str | None) -> None:
        """Revoke the presented session. Safe to call repeatedly or without one."""
        if not refresh_token:
            return

        session = self.sessions.get_by_token_hash(hash_token(refresh_token))
        if session is None or session.revoked_at is not None:
            return

        self.sessions.revoke(session)
        self.db.commit()

    def logout_all(self, user: User) -> int:
        revoked = self.sessions.revoke_all(user.id)
        self.db.commit()
        return revoked

    # --- Legacy bearer flow (kept for pre-Phase-2 clients) ----------------

    def login_legacy(self, payload: SigninRequest) -> TokenResponse:
        user = self.authenticate(payload.email, payload.password)
        return TokenResponse(access_token=create_access_token(user.id))
