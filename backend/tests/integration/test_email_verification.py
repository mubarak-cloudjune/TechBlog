"""Email verification: codes, expiry, reuse, resend and development delivery."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import get_settings
from app.database.connection import engine
from tests.conftest import USER, bootstrap_csrf, csrf_headers, signup


def _verify(client: TestClient, email: str = USER["email"], token: str = ""):
    return client.post(
        "/api/v1/auth/verify-email",
        json={"email": email, "token": token},
        headers=csrf_headers(client),
    )


def _latest_code(outbox) -> str:
    messages = outbox()
    assert messages, "no message was written to the development outbox"
    return str(messages[-1]["code"])


def test_signup_sends_a_verification_code(client: TestClient, signed_up: dict, outbox) -> None:
    messages = outbox()

    assert len(messages) == 1
    assert messages[0]["to"] == USER["email"]
    assert "Verify" in str(messages[0]["subject"])
    assert len(_latest_code(outbox)) == 6


def test_code_is_not_written_to_the_log(
    client: TestClient, signed_up: dict, outbox, caplog: pytest.LogCaptureFixture
) -> None:
    code = _latest_code(outbox)

    with caplog.at_level(logging.DEBUG):
        client.post("/api/v1/auth/resend-verification", headers=csrf_headers(client))

    assert code not in caplog.text


def test_valid_code_verifies_the_account(client: TestClient, signed_up: dict, outbox) -> None:
    response = _verify(client, token=_latest_code(outbox))

    assert response.status_code == 200
    assert response.json() == {"verified": True, "message": "Email verified"}
    assert client.get("/api/v1/auth/me").json()["emailVerified"] is True


def test_wrong_code_is_rejected(client: TestClient, signed_up: dict, outbox) -> None:
    correct = _latest_code(outbox)
    wrong = "000000" if correct != "000000" else "111111"

    response = _verify(client, token=wrong)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_VERIFICATION_CODE"
    assert client.get("/api/v1/auth/me").json()["emailVerified"] is False


def test_wrong_code_attempts_are_capped(
    client: TestClient, signed_up: dict, outbox
) -> None:
    correct = _latest_code(outbox)
    wrong = "000000" if correct != "000000" else "111111"

    for _ in range(5):
        response = _verify(client, token=wrong)
        assert response.status_code == 400

    blocked = _verify(client, token=wrong)

    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "OTP_ATTEMPTS_EXCEEDED"


def test_resend_observes_cooldown(
    client: TestClient,
    signed_up: dict,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(get_settings(), "resend_verification_cooldown_seconds", 3600)

    response = client.post("/api/v1/auth/resend-verification", headers=csrf_headers(client))

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "OTP_RESEND_COOLDOWN"
    assert response.headers["retry-after"]


def test_unknown_email_gets_the_same_error(client: TestClient, signed_up: dict, outbox) -> None:
    known_response = _verify(client, token="000000")
    unknown_response = _verify(client, email="nobody@example.com", token=_latest_code(outbox))

    assert known_response.status_code == unknown_response.status_code == 400
    assert known_response.json() == unknown_response.json()


def test_a_code_cannot_be_used_twice(client: TestClient, signed_up: dict, outbox) -> None:
    code = _latest_code(outbox)

    assert _verify(client, token=code).status_code == 200
    assert _verify(client, token=code).status_code == 400


def test_expired_code_is_rejected(client: TestClient, signed_up: dict, outbox) -> None:
    code = _latest_code(outbox)
    with engine.begin() as connection:
        past = datetime.now(timezone.utc) - timedelta(hours=1)
        connection.execute(
            text("UPDATE email_verification_tokens SET expires_at = :past"),
            {"past": past.strftime("%Y-%m-%d %H:%M:%S.%f")},
        )

    response = _verify(client, token=code)

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_VERIFICATION_CODE"


def test_resend_invalidates_the_previous_code(
    client: TestClient, signed_up: dict, outbox
) -> None:
    first_code = _latest_code(outbox)

    resent = client.post("/api/v1/auth/resend-verification", headers=csrf_headers(client))

    assert resent.status_code == 200
    assert len(outbox()) == 2
    second_code = _latest_code(outbox)

    # A six-digit collision is astronomically unlikely but not impossible; only
    # assert the supersede behaviour when the codes actually differ.
    if second_code != first_code:
        assert _verify(client, token=first_code).status_code == 400
    assert _verify(client, token=second_code).status_code == 200


def test_resend_requires_authentication(client: TestClient) -> None:
    bootstrap_csrf(client)

    response = client.post("/api/v1/auth/resend-verification", headers=csrf_headers(client))

    assert response.status_code == 401


def test_development_only_code_exposure(
    client: TestClient, outbox, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "expose_dev_codes", True)

    response = signup(client, email="devmode@example.com")

    assert response.status_code == 201
    assert response.json()["devCode"] == _latest_code(outbox)


def test_codes_are_absent_from_responses_in_test_environment(
    client: TestClient, signed_up: dict
) -> None:
    assert signed_up["devCode"] is None
