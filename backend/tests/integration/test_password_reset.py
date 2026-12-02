"""Forgot-password flow: generic responses, OTP limits and session revocation."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import jwt as pyjwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import get_settings
from app.database.connection import engine
from tests.conftest import USER, bootstrap_csrf, csrf_headers, signin, signup

NEW_PASSWORD = "brand-new-password-7"


def _forgot(client: TestClient, email: str = USER["email"]):
    return client.post(
        "/api/v1/auth/forgot-password", json={"email": email}, headers=csrf_headers(client)
    )


def _verify_otp(client: TestClient, code: str, email: str = USER["email"]):
    return client.post(
        "/api/v1/auth/verify-reset-otp",
        json={"email": email, "code": code},
        headers=csrf_headers(client),
    )


def _reset(client: TestClient, reset_token: str, password: str = NEW_PASSWORD):
    return client.post(
        "/api/v1/auth/reset-password",
        json={"password": password, "resetToken": reset_token},
        headers=csrf_headers(client),
    )


def _latest_otp(outbox) -> str:
    messages = outbox()
    assert messages, "no reset email was written to the outbox"
    return str(messages[-1]["code"])


def _request_and_verify(client: TestClient, outbox) -> str:
    assert _forgot(client).status_code == 200
    return str(_verify_otp(client, _latest_otp(outbox)).json()["resetToken"])


def test_forgot_password_for_unknown_email_is_generic(client: TestClient, outbox) -> None:
    bootstrap_csrf(client)

    response = _forgot(client, email="nobody@example.com")

    assert response.status_code == 200
    assert response.json()["message"] == (
        "If an account exists for that email, a reset code has been sent."
    )
    assert outbox() == []


def test_forgot_password_sends_a_code_and_returns_the_same_body(
    client: TestClient, signed_up: dict, outbox
) -> None:
    known = _forgot(client)
    unknown = _forgot(client, email="nobody@example.com")

    assert known.status_code == 200
    assert known.json() == unknown.json()

    reset_messages = [
        message for message in outbox() if "reset" in str(message["subject"]).lower()
    ]
    assert len(reset_messages) == 1
    assert reset_messages[0]["to"] == USER["email"]
    assert len(_latest_otp(outbox)) == 6


def test_forgot_password_never_returns_the_code_in_the_test_environment(
    client: TestClient, signed_up: dict, outbox
) -> None:
    response = _forgot(client)

    assert response.json()["devCode"] is None
    assert _latest_otp(outbox) not in response.text


def test_wrong_otp_is_rejected(client: TestClient, signed_up: dict, outbox) -> None:
    correct = _latest_otp(outbox)
    assert _forgot(client).status_code == 200
    wrong = "000000" if _latest_otp(outbox) != "000000" else "111111"

    response = _verify_otp(client, wrong)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_RESET_CODE"
    assert correct  # the first code existed and was superseded


def test_otp_attempts_are_capped(client: TestClient, signed_up: dict, outbox) -> None:
    assert _forgot(client).status_code == 200
    wrong = "000000" if _latest_otp(outbox) != "000000" else "111111"

    for _ in range(5):
        assert _verify_otp(client, wrong).status_code == 400

    blocked = _verify_otp(client, wrong)

    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "OTP_ATTEMPTS_EXCEEDED"


def test_expired_otp_is_rejected(client: TestClient, signed_up: dict, outbox) -> None:
    assert _forgot(client).status_code == 200
    code = _latest_otp(outbox)
    past = datetime.now(timezone.utc) - timedelta(minutes=30)
    with engine.begin() as connection:
        connection.execute(
            text("UPDATE password_reset_tokens SET expires_at = :past"),
            {"past": past.strftime("%Y-%m-%d %H:%M:%S.%f")},
        )

    response = _verify_otp(client, code)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_RESET_CODE"


def test_valid_otp_returns_a_short_lived_reset_token(
    client: TestClient, signed_up: dict, outbox
) -> None:
    assert _forgot(client).status_code == 200

    response = _verify_otp(client, _latest_otp(outbox))

    assert response.status_code == 200
    body = response.json()
    assert body["expiresInMinutes"] == 10
    assert body["resetToken"].count(".") == 2  # a signed JWT
    assert "password" not in response.text.lower()


def test_verified_otp_cannot_be_verified_twice(
    client: TestClient, signed_up: dict, outbox
) -> None:
    assert _forgot(client).status_code == 200
    code = _latest_otp(outbox)

    assert _verify_otp(client, code).status_code == 200
    assert _verify_otp(client, code).status_code in (400, 429)


@pytest.mark.parametrize("weak", ["short1", "nodigitsatall", "A1"])
def test_reset_rejects_weak_passwords(
    client: TestClient, signed_up: dict, outbox, weak: str
) -> None:
    reset_token = _request_and_verify(client, outbox)

    response = _reset(client, reset_token, password=weak)

    assert response.status_code == 422


def test_successful_reset_changes_the_password_and_revokes_sessions(
    client: TestClient, signed_up: dict, outbox
) -> None:
    stale_refresh = client.cookies.get("aether_refresh_token")
    reset_token = _request_and_verify(client, outbox)

    response = _reset(client, reset_token)

    assert response.status_code == 200
    assert "sign in again" in response.json()["message"].lower()
    # Cookies on this browser are cleared by the reset.
    assert not client.cookies.get("aether_access_token")

    # Every session is gone.
    bootstrap_csrf(client)
    client.cookies.set("aether_refresh_token", stale_refresh, path="/api/v1/auth")
    assert client.post(
        "/api/v1/auth/refresh", headers=csrf_headers(client)
    ).status_code == 401
    client.cookies.delete("aether_refresh_token", path="/api/v1/auth")

    assert signin(client, password=USER["password"]).status_code == 401
    assert signin(client, password=NEW_PASSWORD).status_code == 200


def test_reset_authorization_cannot_be_reused(
    client: TestClient, signed_up: dict, outbox
) -> None:
    reset_token = _request_and_verify(client, outbox)

    assert _reset(client, reset_token).status_code == 200
    bootstrap_csrf(client)
    second = _reset(client, reset_token, password="another-pass-8")

    assert second.status_code == 401
    assert second.json()["error"]["code"] == "INVALID_RESET_TOKEN"


def test_garbage_reset_token_is_rejected(client: TestClient, signed_up: dict) -> None:
    response = _reset(client, "not-a-real-token-value")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_RESET_TOKEN"


def test_expired_reset_authorization_is_rejected(
    client: TestClient, signed_up: dict, outbox
) -> None:
    reset_token = _request_and_verify(client, outbox)
    payload = pyjwt.decode(reset_token, options={"verify_signature": False})
    settings = get_settings()
    past = datetime.now(timezone.utc) - timedelta(minutes=30)

    expired = pyjwt.encode(
        {
            "sub": payload["sub"],
            "typ": "password_reset",
            "jti": payload["jti"],
            "exp": past,
            "iat": past,
        },
        settings.secret_key,
        algorithm=settings.jwt_algorithm,
    )

    response = _reset(client, expired)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_RESET_TOKEN"


def test_access_token_cannot_be_used_as_a_reset_authorization(
    client: TestClient, signed_up: dict
) -> None:
    access = client.cookies.get("aether_access_token")

    response = _reset(client, access)

    assert response.status_code == 401


def test_reset_authorization_for_an_unknown_token_row_is_rejected(
    client: TestClient, signed_up: dict, outbox
) -> None:
    reset_token = _request_and_verify(client, outbox)
    payload = pyjwt.decode(reset_token, options={"verify_signature": False})
    settings = get_settings()

    with engine.begin() as connection:
        connection.execute(text("DELETE FROM password_reset_tokens"))

    forged = pyjwt.encode(
        {
            "sub": payload["sub"],
            "typ": "password_reset",
            "jti": str(uuid.uuid4()),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=10),
            "iat": datetime.now(timezone.utc),
        },
        settings.secret_key,
        algorithm=settings.jwt_algorithm,
    )

    assert _reset(client, forged).status_code == 401
