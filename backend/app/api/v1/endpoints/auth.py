"""Authentication endpoints (Phase 2: cookie sessions, CSRF, verification, reset).

Design notes that the OpenAPI description repeats for API consumers:

* Tokens are delivered **only** through HttpOnly cookies. No response body
  contains an access token, a refresh token or a code hash.
* Unsafe requests made with a cookie session must send `X-CSRF-Token`, matching
  the value of the readable `aether_csrf_token` cookie (obtained from
  `GET /api/v1/auth/csrf`).
* `devCode` is populated only in development so the UI can be exercised without
  a mailbox. It is `null` in staging and production.
"""

from __future__ import annotations

from fastapi import APIRouter, Request, Response, status

from app.api.dependencies import (
    AuthServiceDep,
    CurrentUser,
    VerificationServiceDep,
)
from app.core.config import get_settings
from app.core.cookies import clear_auth_cookies, set_auth_cookies, set_csrf_cookie
from app.core.csrf import issue_csrf_token
from app.core.ratelimit import enforce_rate_limit
from app.schemas.auth import (
    AuthResponse,
    CsrfResponse,
    EmailVerificationResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    ResendVerificationResponse,
    ResetPasswordRequest,
    SigninRequest,
    SignupRequest,
    SignupResponse,
    TokenResponse,
    VerifyEmailRequest,
    VerifyResetOtpRequest,
    VerifyResetOtpResponse,
)
from app.schemas.common import ErrorResponse, MessageResponse
from app.schemas.user import UserCreate, UserProfile, UserResponse
from app.services.auth_service import ClientMetadata

router = APIRouter(prefix="/auth", tags=["Authentication"])

settings = get_settings()

_ERR_401 = {
    "model": ErrorResponse,
    "description": "Invalid credentials or a missing/expired session.",
    "content": {
        "application/json": {
            "example": {
                "error": {"code": "INVALID_CREDENTIALS", "message": "Invalid email or password"},
                "message": "Invalid email or password",
            }
        }
    },
}

_ERR_403_CSRF = {
    "model": ErrorResponse,
    "description": "CSRF validation failed (missing or mismatched token, or a foreign origin).",
    "content": {
        "application/json": {
            "example": {
                "error": {
                    "code": "CSRF_TOKEN_MISSING",
                    "message": "Missing X-CSRF-Token header.",
                },
                "message": "Missing X-CSRF-Token header.",
            }
        }
    },
}

_ERR_409_EMAIL = {
    "model": ErrorResponse,
    "description": "An account with this email already exists.",
    "content": {
        "application/json": {
            "example": {
                "error": {"code": "EMAIL_TAKEN", "message": "An account with this email already exists."},
                "message": "An account with this email already exists.",
            }
        }
    },
}

_ERR_422 = {"model": ErrorResponse, "description": "Payload validation failed."}

_ERR_429 = {
    "model": ErrorResponse,
    "description": "Too many attempts. Wait for the `Retry-After` interval.",
    "content": {
        "application/json": {
            "example": {
                "error": {
                    "code": "RATE_LIMITED",
                    "message": "Too many requests. Please wait before trying again.",
                },
                "message": "Too many requests. Please wait before trying again.",
            }
        }
    },
}

_SESSION_DESCRIPTION = (
    "On success the response sets three cookies: `aether_access_token` "
    "(HttpOnly, 15 minutes), `aether_refresh_token` (HttpOnly, 7 days, scoped to "
    "`/api/v1/auth`) and `aether_csrf_token` (readable by the SPA). Tokens are "
    "never returned in the body."
)


@router.get(
    "/csrf",
    response_model=CsrfResponse,
    summary="Bootstrap a CSRF token",
    description=(
        "Issues a CSRF token and stores it in the readable `aether_csrf_token` "
        "cookie. Send the same value back in the `X-CSRF-Token` header on every "
        "POST/PUT/PATCH/DELETE request that carries a session cookie.\n\n"
        "The token is not a credential: it only proves that the request was "
        "assembled by a page on an allowed origin that could read this cookie."
    ),
    responses={200: {"description": "A fresh CSRF token."}},
)
def bootstrap_csrf(response: Response) -> CsrfResponse:
    token = issue_csrf_token()
    set_csrf_cookie(response, token)
    return CsrfResponse(csrf_token=token)


@router.post(
    "/signup",
    response_model=SignupResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a reader account",
    description=(
        "Registers a new account with the `reader` role, `emailVerified = false` "
        "and an Argon2 password hash. A verification code is emailed (in "
        "development it is also returned as `devCode`).\n\n"
        "The account is signed in immediately: cookies are set, exactly as for "
        "`POST /auth/signin`. Elevated roles are never granted here.\n\n"
        f"{_SESSION_DESCRIPTION}"
    ),
    responses={
        201: {"description": "Account created and signed in."},
        409: _ERR_409_EMAIL,
        422: _ERR_422,
        429: _ERR_429,
    },
)
def signup(
    payload: SignupRequest,
    request: Request,
    response: Response,
    auth_service: AuthServiceDep,
    verification_service: VerificationServiceDep,
) -> SignupResponse:
    enforce_rate_limit(
        request,
        bucket="signup",
        limit=settings.rate_limit_signup,
        window_seconds=settings.rate_limit_signup_window_seconds,
    )

    user = auth_service.register(payload)
    code = verification_service.send_verification(user)
    session = auth_service.issue_session(user, ClientMetadata.from_request(request))

    set_auth_cookies(
        response,
        access_token=session.access_token,
        refresh_token=session.refresh_token,
        csrf_token=issue_csrf_token(),
    )

    return SignupResponse(
        user=UserProfile.model_validate(session.user),
        message="Account created",
        dev_code=code if settings.expose_one_time_codes else None,
    )


@router.post(
    "/signin",
    response_model=AuthResponse,
    summary="Sign in and start a session",
    description=(
        "Validates the credentials and opens a refresh session. Unknown email, "
        "wrong password and inactive accounts all fail with 401; the code "
        "distinguishes an inactive account (`ACCOUNT_INACTIVE`).\n\n"
        f"{_SESSION_DESCRIPTION}"
    ),
    responses={
        200: {"description": "Signed in; cookies set."},
        401: _ERR_401,
        422: _ERR_422,
        429: _ERR_429,
    },
)
def signin(
    payload: SigninRequest,
    request: Request,
    response: Response,
    auth_service: AuthServiceDep,
) -> AuthResponse:
    enforce_rate_limit(
        request,
        bucket="signin",
        subject=payload.email,
        limit=settings.rate_limit_signin,
        window_seconds=settings.rate_limit_signin_window_seconds,
    )

    session = auth_service.signin(payload, ClientMetadata.from_request(request))
    set_auth_cookies(
        response,
        access_token=session.access_token,
        refresh_token=session.refresh_token,
        csrf_token=issue_csrf_token(),
    )

    return AuthResponse(user=UserProfile.model_validate(session.user), message="Signed in")


@router.post(
    "/refresh",
    response_model=AuthResponse,
    summary="Rotate the refresh token",
    description=(
        "Reads the HttpOnly refresh cookie, validates the stored session, then "
        "**rotates** the token: the presented token is revoked and a new one is "
        "issued. Replaying a revoked token revokes every session for that user "
        "(theft detection).\n\n"
        "Requires the CSRF header, because it acts on a cookie session."
    ),
    responses={
        200: {"description": "New access and refresh cookies set."},
        401: _ERR_401,
        403: _ERR_403_CSRF,
    },
)
def refresh(
    request: Request,
    response: Response,
    auth_service: AuthServiceDep,
) -> AuthResponse:
    raw_refresh = request.cookies.get(settings.refresh_cookie_name)
    session = auth_service.refresh(raw_refresh, ClientMetadata.from_request(request))

    set_auth_cookies(
        response,
        access_token=session.access_token,
        refresh_token=session.refresh_token,
        csrf_token=issue_csrf_token(),
    )

    return AuthResponse(user=UserProfile.model_validate(session.user), message="Session refreshed")


@router.get(
    "/me",
    response_model=UserProfile,
    summary="Get the signed-in reader",
    description=(
        "Returns the profile of the user identified by the access cookie (or a "
        "bearer token) and 401 when there is no valid session. The user id always "
        "comes from the signed token, never from the request body or query."
    ),
    responses={
        200: {"description": "The authenticated reader."},
        401: _ERR_401,
    },
)
def read_me(current_user: CurrentUser) -> UserProfile:
    return UserProfile.model_validate(current_user)


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Sign out",
    description=(
        "Revokes the current refresh session and clears all authentication "
        "cookies. Idempotent: repeating it, or calling it without a session, still "
        "returns 200 so the SPA can always settle into a signed-out state."
    ),
    responses={
        200: {"description": "Signed out; cookies cleared."},
        403: _ERR_403_CSRF,
    },
)
def logout(request: Request, response: Response, auth_service: AuthServiceDep) -> MessageResponse:
    auth_service.logout(request.cookies.get(settings.refresh_cookie_name))
    clear_auth_cookies(response)
    return MessageResponse(message="Signed out")


@router.post(
    "/logout-all",
    response_model=MessageResponse,
    summary="Sign out everywhere",
    description=(
        "Revokes every active refresh session for the authenticated reader and "
        "clears the current cookies. Other devices keep their access token until "
        "it expires (≤ 15 minutes) but can no longer refresh."
    ),
    responses={
        200: {"description": "All sessions revoked."},
        401: _ERR_401,
        403: _ERR_403_CSRF,
    },
)
def logout_all(
    response: Response,
    current_user: CurrentUser,
    auth_service: AuthServiceDep,
) -> MessageResponse:
    revoked = auth_service.logout_all(current_user)
    clear_auth_cookies(response)
    return MessageResponse(message=f"Signed out of {revoked} session(s)")


@router.post(
    "/verify-email",
    response_model=EmailVerificationResponse,
    summary="Verify an email address",
    description=(
        "Consumes the one-time code emailed at signup (or by "
        "`POST /auth/resend-verification`), marks the account verified and burns "
        "the code. Unknown address, wrong code, reused code and expired code all "
        "return the same 400 response."
    ),
    responses={
        200: {"description": "Email verified."},
        400: {
            "model": ErrorResponse,
            "description": "Invalid, expired or already-used code.",
            "content": {
                "application/json": {
                    "example": {
                        "error": {
                            "code": "INVALID_VERIFICATION_CODE",
                            "message": "This code is invalid or has expired.",
                        },
                        "message": "This code is invalid or has expired.",
                    }
                }
            },
        },
        422: _ERR_422,
        429: _ERR_429,
    },
)
def verify_email(
    payload: VerifyEmailRequest,
    request: Request,
    verification_service: VerificationServiceDep,
) -> EmailVerificationResponse:
    enforce_rate_limit(
        request,
        bucket="verify-email",
        subject=payload.email,
        limit=settings.rate_limit_otp_verify,
        window_seconds=settings.rate_limit_otp_verify_window_seconds,
    )
    verification_service.verify_email(payload.email, payload.token)
    return EmailVerificationResponse(message="Email verified")


@router.post(
    "/resend-verification",
    response_model=ResendVerificationResponse,
    summary="Resend the verification code",
    description=(
        "Issues a new verification code for the authenticated reader and "
        "invalidates any earlier one. Authenticated on purpose: it takes no email "
        "in the body, so it cannot be used to probe for accounts."
    ),
    responses={
        200: {"description": "A new code was sent."},
        401: _ERR_401,
        403: _ERR_403_CSRF,
        429: _ERR_429,
    },
)
def resend_verification(
    request: Request,
    current_user: CurrentUser,
    verification_service: VerificationServiceDep,
) -> ResendVerificationResponse:
    enforce_rate_limit(
        request,
        bucket="resend-verification",
        subject=str(current_user.id),
        limit=settings.rate_limit_resend_verification,
        window_seconds=settings.rate_limit_resend_verification_window_seconds,
    )
    code = verification_service.send_verification(current_user)
    return ResendVerificationResponse(
        message="If the account needs verification, a new code has been sent.",
        dev_code=code if settings.expose_one_time_codes else None,
    )


@router.post(
    "/forgot-password",
    response_model=ForgotPasswordResponse,
    summary="Request a password reset code",
    description=(
        "Emails a 6-digit reset code when the address belongs to an active "
        "account. The response is identical either way, so the endpoint cannot be "
        "used to enumerate accounts.\n\n"
        "In development the code is also returned as `devCode`."
    ),
    responses={
        200: {"description": "Generic acknowledgement."},
        422: _ERR_422,
        429: _ERR_429,
    },
)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    verification_service: VerificationServiceDep,
) -> ForgotPasswordResponse:
    enforce_rate_limit(
        request,
        bucket="forgot-password",
        subject=payload.email,
        limit=settings.rate_limit_password_reset,
        window_seconds=settings.rate_limit_password_reset_window_seconds,
    )
    code = verification_service.request_password_reset(payload.email)
    return ForgotPasswordResponse(
        dev_code=code if (code and settings.expose_one_time_codes) else None,
    )


@router.post(
    "/verify-reset-otp",
    response_model=VerifyResetOtpResponse,
    summary="Exchange a reset code for a reset authorization",
    description=(
        "Validates the emailed 6-digit code and returns a short-lived `resetToken` "
        "JWT (10 minutes, single use). Failed attempts are counted and capped; a "
        "verified code cannot be verified a second time."
    ),
    responses={
        200: {"description": "Reset authorization issued."},
        400: {
            "model": ErrorResponse,
            "description": "Invalid or expired code.",
            "content": {
                "application/json": {
                    "example": {
                        "error": {"code": "INVALID_RESET_CODE", "message": "Incorrect code."},
                        "message": "Incorrect code.",
                    }
                }
            },
        },
        422: _ERR_422,
        429: _ERR_429,
    },
)
def verify_reset_otp(
    payload: VerifyResetOtpRequest,
    request: Request,
    verification_service: VerificationServiceDep,
) -> VerifyResetOtpResponse:
    enforce_rate_limit(
        request,
        bucket="verify-reset-otp",
        subject=payload.email,
        limit=settings.rate_limit_otp_verify,
        window_seconds=settings.rate_limit_otp_verify_window_seconds,
    )
    token, expires_in_minutes = verification_service.verify_reset_otp(
        payload.email, payload.code
    )
    return VerifyResetOtpResponse(
        reset_token=token, expires_in_minutes=expires_in_minutes
    )


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    summary="Set a new password",
    description=(
        "Completes the reset with the `resetToken` from `/auth/verify-reset-otp`. "
        "The new password is policy-checked and Argon2-hashed, the reset "
        "authorization is burned, and **every** existing session is revoked. "
        "Authentication cookies on this browser are cleared."
    ),
    responses={
        200: {"description": "Password updated; all sessions revoked."},
        401: {
            "model": ErrorResponse,
            "description": "Invalid, expired or already-used reset authorization.",
            "content": {
                "application/json": {
                    "example": {
                        "error": {
                            "code": "INVALID_RESET_TOKEN",
                            "message": "This reset authorization is invalid or has expired.",
                        },
                        "message": "This reset authorization is invalid or has expired.",
                    }
                }
            },
        },
        422: _ERR_422,
    },
)
def reset_password(
    payload: ResetPasswordRequest,
    response: Response,
    verification_service: VerificationServiceDep,
) -> MessageResponse:
    verification_service.reset_password(payload.reset_token, payload.password)
    clear_auth_cookies(response)
    return MessageResponse(message="Password updated. Please sign in again.")


# --- Legacy (pre-Phase-2) endpoints -------------------------------------------
# Kept working for existing clients and the Phase 1 test suite; hidden from the
# public schema because they return a bearer token in the response body.


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register (legacy, deprecated)",
    description=(
        "Pre-Phase-2 registration contract (username instead of display name). "
        "Superseded by `POST /api/v1/auth/signup`, which issues cookie sessions and "
        "starts email verification."
    ),
    deprecated=True,
    responses={
        201: {"description": "Account created."},
        409: _ERR_409_EMAIL,
        422: _ERR_422,
    },
)
def register_legacy(payload: UserCreate, auth_service: AuthServiceDep) -> UserResponse:
    return UserResponse.model_validate(auth_service.register_legacy(payload))


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Log in (legacy, deprecated)",
    description=(
        "Pre-Phase-2 login contract: returns a bearer token in the response body. "
        "Superseded by `POST /api/v1/auth/signin`, which keeps tokens in HttpOnly "
        "cookies only."
    ),
    deprecated=True,
    responses={
        200: {"description": "Authenticated."},
        401: _ERR_401,
        422: _ERR_422,
    },
)
def login_legacy(payload: LoginRequest, auth_service: AuthServiceDep) -> TokenResponse:
    return auth_service.login_legacy(payload)
