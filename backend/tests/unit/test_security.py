"""Unit tests for password hashing, JWTs and authorization helpers."""

from __future__ import annotations

from datetime import timedelta

import uuid

import jwt as pyjwt
import pytest

from app.core.exceptions import NotFoundError
from app.core.permissions import ensure_owner
from app.core.security import (
    create_access_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.user import User


def test_hash_is_never_the_plaintext_and_verifies() -> None:
    hashed = hash_password("super-secret-value")

    assert hashed != "super-secret-value"
    assert verify_password("super-secret-value", hashed)
    assert not verify_password("wrong-value", hashed)


def test_hashes_are_salted() -> None:
    assert hash_password("same-password") != hash_password("same-password")


def test_access_token_roundtrip_carries_subject() -> None:
    token = create_access_token(subject=42)
    payload = decode_token(token)

    assert payload["sub"] == "42"
    assert "exp" in payload


def test_expired_token_is_rejected() -> None:
    token = create_access_token(subject=1, expires_delta=timedelta(seconds=-5))

    with pytest.raises(pyjwt.InvalidTokenError):
        decode_token(token)


def test_token_with_foreign_signature_is_rejected() -> None:
    token = pyjwt.encode(
        {"sub": "1"}, "a-completely-different-secret-key-0123456789", algorithm="HS256"
    )

    with pytest.raises(pyjwt.InvalidTokenError):
        decode_token(token)


def test_ensure_owner_allows_the_owner() -> None:
    owner_id = uuid.uuid4()
    ensure_owner(owner_id, User(id=owner_id, name="A", email="a@example.com", hashed_password="x"))


def test_ensure_owner_hides_foreign_resources() -> None:
    with pytest.raises(NotFoundError):
        ensure_owner(
            uuid.uuid4(),
            User(id=uuid.uuid4(), name="B", email="b@example.com", hashed_password="x"),
        )
