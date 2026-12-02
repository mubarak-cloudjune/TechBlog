"""Password hashing, JWT and opaque-token helpers.

No HTTP concerns live here: this module only knows about cryptography so it can
be unit-tested and reused by services. Nothing here logs a secret.

Token strategy (Phase 2):

* **Access token** — short-lived HS256 JWT, `typ="access"`, identifies the user
  in `sub`. Sent in an HttpOnly cookie (or, for backwards compatibility, as a
  bearer token).
* **Refresh token** — opaque 384-bit random value. The database keeps only its
  SHA-256 hash, and the raw value never leaves the HttpOnly cookie.
* **Email verification / password reset codes** — 6-digit cryptographically
  random codes, stored only as SHA-256 hashes.
* **Password reset authorization** — short-lived HS256 JWT, `typ="password_reset"`,
  carrying the OTP row id in `jti` so a completed reset can invalidate it.
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from pwdlib import PasswordHash

from app.core.config import get_settings

# Argon2 (pwdlib's recommended configuration) with a per-hash salt.
_password_hasher = PasswordHash.recommended()

ACCESS_TOKEN_TYPE = "access"
PASSWORD_RESET_TOKEN_TYPE = "password_reset"


# --- Passwords -----------------------------------------------------------------


def hash_password(password: str) -> str:
    """Return a salted Argon2 hash for the given plaintext password."""
    return _password_hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Return True when the plaintext matches the stored hash."""
    return _password_hasher.verify(plain_password, hashed_password)


# A real hash of an unguessable value. Verifying against it when the account does
# not exist keeps "unknown email" and "wrong password" on the same code path, so
# response timing does not reveal which emails are registered.
_DUMMY_PASSWORD_HASH = _password_hasher.hash(secrets.token_urlsafe(32))


def verify_password_or_dummy(plain_password: str, hashed_password: str | None) -> bool:
    """Constant-work password check used by the sign-in flow."""
    if hashed_password is None:
        _password_hasher.verify(plain_password, _DUMMY_PASSWORD_HASH)
        return False
    return _password_hasher.verify(plain_password, hashed_password)


# --- JWT -----------------------------------------------------------------------


def _encode(payload: dict[str, Any]) -> str:
    settings = get_settings()
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def create_access_token(
    subject: str | uuid.UUID,
    expires_delta: timedelta | None = None,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """Create a signed JWT access token.

    `subject` becomes the `sub` claim; callers pass the user primary key.
    """
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.access_token_expire_minutes)
    )

    payload: dict[str, Any] = {
        "sub": str(subject),
        "typ": ACCESS_TOKEN_TYPE,
        "exp": expire,
        "iat": now,
        "jti": uuid.uuid4().hex,
    }
    if extra_claims:
        payload.update(extra_claims)

    return _encode(payload)


def create_password_reset_authorization(
    user_id: uuid.UUID, reset_token_id: uuid.UUID
) -> str:
    """Issue the short-lived credential that authorizes a single password reset."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "typ": PASSWORD_RESET_TOKEN_TYPE,
        "jti": str(reset_token_id),
        "exp": now + timedelta(minutes=settings.password_reset_authorization_ttl_minutes),
        "iat": now,
    }
    return _encode(payload)


def decode_token(token: str, expected_type: str | None = None) -> dict[str, Any]:
    """Decode and verify a JWT.

    Raises `jwt.exceptions.InvalidTokenError` (or a subclass such as
    `ExpiredSignatureError`) when the signature, the expiry or the token type is
    invalid. Checking `typ` stops a reset authorization from being replayed as an
    access token and vice versa.
    """
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.secret_key,
        algorithms=[settings.jwt_algorithm],
        options={"require": ["exp", "sub"]},
    )

    if expected_type is not None and payload.get("typ") != expected_type:
        raise jwt.InvalidTokenError("Unexpected token type")

    return payload


# --- Opaque tokens -------------------------------------------------------------


def generate_opaque_token(num_bytes: int = 48) -> str:
    """Return a URL-safe, cryptographically secure random token (384 bits)."""
    return secrets.token_urlsafe(num_bytes)


def hash_token(raw_token: str) -> str:
    """Return the SHA-256 hex digest used to store tokens at rest.

    SHA-256 (not Argon2) is deliberate: these values are high-entropy random
    strings, so key stretching adds nothing, while the hash stays cheap enough
    for an indexed lookup on every refresh.
    """
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_numeric_code(digits: int = 6) -> str:
    """Return a uniformly random numeric one-time code, zero-padded."""
    upper_bound = 10**digits
    return f"{secrets.randbelow(upper_bound):0{digits}d}"
