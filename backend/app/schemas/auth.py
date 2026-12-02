"""Authentication request/response contracts.

Two rules shape these schemas:

* No response body ever contains an access token, refresh token, password hash or
  the stored hash of a one-time code.
* `dev_code` is populated **only** in development (see
  `Settings.expose_one_time_codes`) so the UI can be exercised without a mailbox.
  It is always `null` in staging and production.
"""

from __future__ import annotations

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.base import CamelModel
from app.schemas.user import UserProfile

_PASSWORD_FIELD = Field(
    ...,
    min_length=1,
    max_length=128,
    examples=["correct-horse-battery-9"],
    description="Plaintext password. Never echoed back, hashed with Argon2 at rest.",
)


class SignupRequest(CamelModel):
    name: str = Field(..., min_length=2, max_length=120, examples=["Sameen"])
    email: EmailStr = Field(..., max_length=255, examples=["sameen@example.com"])
    password: str = _PASSWORD_FIELD

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        return value.strip()


class SigninRequest(CamelModel):
    email: EmailStr = Field(..., max_length=255, examples=["sameen@example.com"])
    password: str = Field(..., min_length=1, max_length=128, examples=["correct-horse-battery-9"])


class AuthResponse(CamelModel):
    """Signed-in profile. Tokens live in HttpOnly cookies, never in this body."""

    user: UserProfile
    message: str = Field(default="Signed in", examples=["Signed in"])


class SignupResponse(CamelModel):
    user: UserProfile
    message: str = Field(default="Account created", examples=["Account created"])
    dev_code: str | None = Field(
        default=None,
        description="Development only: the emailed verification code. Null everywhere else.",
    )


class CsrfResponse(CamelModel):
    csrf_token: str = Field(..., examples=["3xJ0n..."])


class VerifyEmailRequest(CamelModel):
    email: EmailStr = Field(..., max_length=255, examples=["sameen@example.com"])
    token: str = Field(
        ...,
        min_length=4,
        max_length=12,
        examples=["482910"],
        description="The one-time code emailed to the address being verified.",
    )

    @field_validator("token")
    @classmethod
    def _strip_token(cls, value: str) -> str:
        return value.strip()


class EmailVerificationResponse(CamelModel):
    verified: bool = True
    message: str = Field(default="Email verified", examples=["Email verified"])


class ResendVerificationResponse(CamelModel):
    message: str = Field(
        default="If the account needs verification, a new code has been sent.",
        examples=["If the account needs verification, a new code has been sent."],
    )
    dev_code: str | None = None


class ForgotPasswordRequest(CamelModel):
    email: EmailStr = Field(..., max_length=255, examples=["sameen@example.com"])


class ForgotPasswordResponse(CamelModel):
    """Deliberately generic: the same body whether or not the account exists."""

    message: str = Field(
        default="If an account exists for that email, a reset code has been sent.",
        examples=["If an account exists for that email, a reset code has been sent."],
    )
    dev_code: str | None = None


class VerifyResetOtpRequest(CamelModel):
    email: EmailStr = Field(..., max_length=255, examples=["sameen@example.com"])
    code: str = Field(..., min_length=6, max_length=6, examples=["482910"])

    @field_validator("code")
    @classmethod
    def _digits_only(cls, value: str) -> str:
        if not value.isdigit():
            raise ValueError("code must contain only digits")
        return value


class VerifyResetOtpResponse(CamelModel):
    reset_token: str = Field(
        ...,
        description="Short-lived authorization passed to POST /auth/reset-password.",
    )
    expires_in_minutes: int = Field(..., examples=[10])


class ResetPasswordRequest(CamelModel):
    password: str = _PASSWORD_FIELD
    reset_token: str = Field(
        ...,
        min_length=16,
        examples=["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."],
        description="The `resetToken` returned by POST /auth/verify-reset-otp.",
    )


# --- Legacy (pre-Phase-2) contracts -------------------------------------------


class LoginRequest(CamelModel):
    email: EmailStr = Field(..., max_length=255, examples=["elena@aetherjournal.dev"])
    password: str = Field(..., min_length=1, max_length=128)


class TokenResponse(BaseModel):
    """Legacy response shape: snake_case keys, exactly as Phase 1 published them."""

    message: str = Field(default="Login successful", examples=["Login successful"])
    access_token: str = Field(..., description="Signed JWT access token.")
    token_type: str = Field(default="bearer", examples=["bearer"])
