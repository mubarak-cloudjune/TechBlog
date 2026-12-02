"""Unit tests for token generation, hashing and token-type separation."""

from __future__ import annotations

import uuid

import jwt as pyjwt
import pytest

from app.core.security import (
    ACCESS_TOKEN_TYPE,
    PASSWORD_RESET_TOKEN_TYPE,
    create_access_token,
    create_password_reset_authorization,
    decode_token,
    generate_numeric_code,
    generate_opaque_token,
    hash_token,
)


def test_hash_token_is_deterministic_sha256() -> None:
    digest = hash_token("a-secret-value")

    assert digest == hash_token("a-secret-value")
    assert len(digest) == 64
    assert digest != hash_token("another-secret-value")
    assert "a-secret-value" not in digest


def test_opaque_tokens_are_unique_and_url_safe() -> None:
    tokens = {generate_opaque_token() for _ in range(50)}

    assert len(tokens) == 50
    assert all(len(token) >= 64 for token in tokens)
    assert all(" " not in token for token in tokens)


def test_numeric_codes_are_six_digits() -> None:
    codes = [generate_numeric_code() for _ in range(25)]

    assert all(len(code) == 6 and code.isdigit() for code in codes)


def test_access_token_carries_its_type_and_subject() -> None:
    user_id = uuid.uuid4()

    payload = decode_token(create_access_token(user_id), expected_type=ACCESS_TOKEN_TYPE)

    assert payload["sub"] == str(user_id)
    assert payload["typ"] == "access"
    assert payload["jti"]


def test_access_token_is_rejected_where_a_reset_authorization_is_expected() -> None:
    token = create_access_token(uuid.uuid4())

    with pytest.raises(pyjwt.InvalidTokenError):
        decode_token(token, expected_type=PASSWORD_RESET_TOKEN_TYPE)


def test_reset_authorization_roundtrip() -> None:
    user_id, row_id = uuid.uuid4(), uuid.uuid4()

    payload = decode_token(
        create_password_reset_authorization(user_id, row_id),
        expected_type=PASSWORD_RESET_TOKEN_TYPE,
    )

    assert payload["sub"] == str(user_id)
    assert payload["jti"] == str(row_id)


def test_tampered_token_is_rejected() -> None:
    token = create_access_token(uuid.uuid4())
    header, payload, signature = token.split(".")

    with pytest.raises(pyjwt.InvalidTokenError):
        decode_token(f"{header}.{payload}.{signature[::-1]}")
