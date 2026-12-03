"""Email verification and password reset rules.

Both flows follow the same shape: generate a high-entropy one-time code, store
only its hash, email the plaintext, and burn the row on success. Nothing here
returns a code to the caller except in development, where the endpoint decides
whether to surface it (`Settings.expose_one_time_codes`).
"""

from __future__ import annotations

import hmac
import logging
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import (
    AuthenticationError,
    BadRequestError,
    RateLimitError,
)
from app.core.passwords import validate_password
from app.core.security import (
    PASSWORD_RESET_TOKEN_TYPE,
    create_password_reset_authorization,
    decode_token,
    generate_numeric_code,
    hash_password,
    hash_token,
)
from app.models.user import User
from app.repositories.auth_session_repository import AuthSessionRepository
from app.repositories.user_repository import UserRepository
from app.repositories.verification_repository import (
    EmailVerificationRepository,
    PasswordResetRepository,
)
from app.services.email_service import EmailSender, get_email_sender

logger = logging.getLogger("techblog.verification")

GENERIC_INVALID_CODE = "This code is invalid or has expired."


class VerificationService:
    def __init__(self, db: Session, email_sender: EmailSender | None = None) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.sessions = AuthSessionRepository(db)
        self.email_tokens = EmailVerificationRepository(db)
        self.reset_tokens = PasswordResetRepository(db)
        self.email = email_sender or get_email_sender()

    # --- Email verification ----------------------------------------------

    def send_verification(self, user: User) -> str:
        """Issue a fresh verification code, invalidating earlier ones.

        Returns the plaintext code so the endpoint can echo it in development
        only; it is never logged.
        """
        settings = get_settings()
        existing = self.email_tokens.latest_for_user(user.id)
        if existing is not None and settings.resend_verification_cooldown_seconds:
            created_at = existing.created_at
            if created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=timezone.utc)
            remaining = settings.resend_verification_cooldown_seconds - int(
                (datetime.now(timezone.utc) - created_at).total_seconds()
            )
            if remaining > 0:
                raise RateLimitError(
                    "Please wait before requesting another verification code.",
                    code="OTP_RESEND_COOLDOWN",
                    headers={"Retry-After": str(remaining)},
                )
        self.email_tokens.invalidate_active(user.id)

        code = generate_numeric_code()
        self.email_tokens.create(
            user_id=user.id,
            token_hash=hash_token(code),
            expires_at=datetime.now(timezone.utc)
            + timedelta(minutes=settings.email_verification_ttl_minutes),
        )
        self.db.commit()

        self.email.send_code(
            recipient=user.email,
            subject="Verify your Tech Blog email address",
            code=code,
            expires_in_minutes=settings.email_verification_ttl_minutes,
        )
        return code

    def verify_email(self, email: str, code: str) -> User:
        """Consume a verification code and mark the account verified."""
        settings = get_settings()
        user = self.users.get_by_email(email)

        # Unknown email and bad code are indistinguishable on purpose.
        if user is None:
            raise BadRequestError(
                GENERIC_INVALID_CODE, code="INVALID_VERIFICATION_CODE"
            )

        token = self.email_tokens.latest_for_user(user.id)
        if token is None or not token.is_usable:
            raise BadRequestError(
                GENERIC_INVALID_CODE, code="INVALID_VERIFICATION_CODE"
            )

        if token.attempts >= settings.password_reset_otp_max_attempts:
            raise RateLimitError(
                "Too many incorrect attempts. Request a new verification code.",
                code="OTP_ATTEMPTS_EXCEEDED",
            )
        if not hmac.compare_digest(token.token_hash, hash_token(code.strip())):
            token.attempts += 1
            self.db.commit()
            raise BadRequestError(
                GENERIC_INVALID_CODE, code="INVALID_VERIFICATION_CODE"
            )

        token.used_at = datetime.now(timezone.utc)
        if not user.email_verified:
            user.email_verified = True
            logger.info("email verified for user %s", user.id)
        self.db.commit()
        return user

    # --- Password reset ---------------------------------------------------

    def request_password_reset(self, email: str) -> str | None:
        """Send a reset OTP when the account exists; always answer generically."""
        settings = get_settings()
        user = self.users.get_by_email(email)

        # Do not reveal whether the address is registered, and never let a
        # deactivated account start a reset.
        if user is None or not user.is_active:
            return None

        self.reset_tokens.invalidate_active(user.id)

        code = generate_numeric_code()
        self.reset_tokens.create(
            user_id=user.id,
            otp_hash=hash_token(code),
            expires_at=datetime.now(timezone.utc)
            + timedelta(minutes=settings.password_reset_otp_ttl_minutes),
        )
        self.db.commit()

        self.email.send_code(
            recipient=user.email,
            subject="Your Tech Blog password reset code",
            code=code,
            expires_in_minutes=settings.password_reset_otp_ttl_minutes,
        )
        return code

    def verify_reset_otp(self, email: str, code: str) -> tuple[str, int]:
        """Exchange a valid OTP for a short-lived password-reset authorization."""
        settings = get_settings()
        user = self.users.get_by_email(email)
        if user is None or not user.is_active:
            raise BadRequestError(
                GENERIC_INVALID_CODE, code="INVALID_RESET_CODE"
            )

        token = self.reset_tokens.latest_for_user(user.id)
        if token is None or token.is_expired or token.used_at is not None:
            raise BadRequestError(
                GENERIC_INVALID_CODE, code="INVALID_RESET_CODE"
            )

        if token.attempts >= settings.password_reset_otp_max_attempts:
            raise RateLimitError(
                "Too many incorrect attempts. Request a new reset code.",
                code="OTP_ATTEMPTS_EXCEEDED",
            )

        if not hmac.compare_digest(token.otp_hash, hash_token(code.strip())):
            token.attempts += 1
            self.db.commit()
            remaining = max(
                0, settings.password_reset_otp_max_attempts - token.attempts
            )
            raise BadRequestError(
                "Incorrect code.",
                code="INVALID_RESET_CODE",
                details={"attemptsRemaining": remaining},
            )

        # A verified OTP cannot be verified twice; the JWT below is what
        # authorizes the reset from here on.
        token.attempts = settings.password_reset_otp_max_attempts
        self.db.commit()

        authorization = create_password_reset_authorization(user.id, token.id)
        return authorization, settings.password_reset_authorization_ttl_minutes

    def reset_password(self, reset_token: str, new_password: str) -> User:
        """Complete a reset: re-hash the password and revoke every session."""
        try:
            payload = decode_token(reset_token, expected_type=PASSWORD_RESET_TOKEN_TYPE)
            user_id = uuid.UUID(str(payload["sub"]))
            token_id = uuid.UUID(str(payload["jti"]))
        except (jwt.InvalidTokenError, KeyError, ValueError, TypeError):
            raise AuthenticationError(
                "This reset authorization is invalid or has expired.",
                code="INVALID_RESET_TOKEN",
            ) from None

        token = self.reset_tokens.get_by_id(token_id)
        if token is None or token.user_id != user_id:
            raise AuthenticationError(
                "This reset authorization is invalid or has expired.",
                code="INVALID_RESET_TOKEN",
            )

        if token.used_at is not None or token.is_expired:
            raise AuthenticationError(
                "This reset authorization is invalid or has expired.",
                code="INVALID_RESET_TOKEN",
            )

        user = self.users.get_by_id(user_id)
        if user is None or not user.is_active:
            raise AuthenticationError(
                "This account is unavailable.", code="ACCOUNT_INACTIVE"
            )

        validate_password(new_password, email=user.email)

        user.hashed_password = hash_password(new_password)
        token.used_at = datetime.now(timezone.utc)
        # A reset is a credential change: assume every device is suspect.
        self.sessions.revoke_all(user.id)
        self.db.commit()

        logger.info("password reset completed for user %s", user.id)
        return user
