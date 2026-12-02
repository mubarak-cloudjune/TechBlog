"""Newsletter and editorial contact flows.

Both endpoints are public and persistent. The development email adapter writes
to the test outbox, which lets these tests assert delivery without a server.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.connection import engine
from app.models.contact_message import ContactMessage
from app.models.newsletter_subscription import NewsletterSubscription
from tests.conftest import csrf_headers, signed_in

VALID_CONTACT = {
    "name": "Ada Lovelace",
    "email": "ada@analyticalengine.org",
    "subject": "Pitch: Sub-millisecond Raft in Rust",
    "message": "A 3,000-word essay on deterministic testing for Raft implementations.",
}


def _subscription(email: str) -> NewsletterSubscription | None:
    with Session(engine) as session:
        return session.scalar(
            select(NewsletterSubscription).where(NewsletterSubscription.email == email)
        )


# --- Newsletter ---------------------------------------------------------------


def test_subscribe_is_public_persistent_and_sends_a_welcome(
    client: TestClient, outbox
) -> None:
    response = client.post(
        "/api/v1/newsletter/subscribe", json={"email": "reader@example.com"}
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["email"] == "reader@example.com"
    assert body["subscribed"] is True
    assert body["alreadySubscribed"] is False
    assert "subscribed" in body["message"].lower()

    stored = _subscription("reader@example.com")
    assert stored is not None and stored.is_active

    messages = outbox()
    assert len(messages) == 1
    assert messages[0]["to"] == "reader@example.com"
    assert "Welcome" in str(messages[0]["subject"])


def test_duplicate_subscribe_is_idempotent_and_normalises_the_email(
    client: TestClient, outbox
) -> None:
    first = client.post(
        "/api/v1/newsletter/subscribe", json={"email": "Reader@Example.com"}
    )
    second = client.post(
        "/api/v1/newsletter/subscribe", json={"email": "  reader@example.COM "}
    )

    assert first.status_code == second.status_code == 200
    assert second.json()["alreadySubscribed"] is True
    assert second.json()["email"] == "reader@example.com"
    assert len(outbox()) == 1  # only the first subscribe sends a welcome

    with Session(engine) as session:
        count = session.scalar(
            select(func.count()).select_from(NewsletterSubscription)
        )
    assert count == 1


def test_invalid_newsletter_email_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/v1/newsletter/subscribe", json={"email": "not-an-email"}
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


def test_unsubscribe_is_idempotent_and_non_enumerating(
    client: TestClient, outbox
) -> None:
    client.post("/api/v1/newsletter/subscribe", json={"email": "gone@example.com"})

    first = client.post(
        "/api/v1/newsletter/unsubscribe", json={"email": "GONE@example.com"}
    )
    second = client.post(
        "/api/v1/newsletter/unsubscribe", json={"email": "gone@example.com"}
    )
    unknown = client.post(
        "/api/v1/newsletter/unsubscribe", json={"email": "nobody@example.com"}
    )

    assert first.status_code == second.status_code == unknown.status_code == 200
    assert first.json()["wasSubscribed"] is True
    assert second.json()["wasSubscribed"] is False
    assert unknown.json()["wasSubscribed"] is False
    assert first.json()["unsubscribed"] is True

    stored = _subscription("gone@example.com")
    assert stored is not None and not stored.is_active


def test_resubscribe_reactivates_the_same_row(client: TestClient, outbox) -> None:
    client.post("/api/v1/newsletter/subscribe", json={"email": "back@example.com"})
    client.post("/api/v1/newsletter/unsubscribe", json={"email": "back@example.com"})

    response = client.post(
        "/api/v1/newsletter/subscribe", json={"email": "back@example.com"}
    )

    assert response.status_code == 200
    assert response.json()["alreadySubscribed"] is False
    stored = _subscription("back@example.com")
    assert stored is not None and stored.is_active
    with Session(engine) as session:
        count = session.scalar(
            select(func.count()).select_from(NewsletterSubscription)
        )
    assert count == 1


def test_database_prevents_duplicate_subscriptions(client: TestClient) -> None:
    with Session(engine) as session:
        session.add(NewsletterSubscription(email="dupe@example.com"))
        session.commit()
        with pytest.raises(IntegrityError):
            session.add(NewsletterSubscription(email="dupe@example.com"))
            session.commit()
        session.rollback()


def test_newsletter_rejects_extra_fields(client: TestClient) -> None:
    response = client.post(
        "/api/v1/newsletter/subscribe",
        json={"email": "reader@example.com", "isAdmin": True},
    )

    assert response.status_code == 422


# --- Contact ------------------------------------------------------------------


def test_contact_submission_is_persisted_and_notified(
    client: TestClient, outbox
) -> None:
    response = client.post("/api/v1/contact", json=VALID_CONTACT)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["ticketId"].startswith("TB-")
    assert body["ticketId"] in body["message"]
    assert body["createdAt"]

    with Session(engine) as session:
        stored = session.scalar(
            select(ContactMessage).where(
                ContactMessage.reference == body["ticketId"]
            )
        )
        assert stored is not None
        assert stored.email == "ada@analyticalengine.org"
        assert stored.subject == VALID_CONTACT["subject"]
        assert stored.name == "Ada Lovelace"
        assert "deterministic testing" in stored.message

    messages = outbox()
    assert len(messages) == 2
    recipients = {message["to"] for message in messages}
    assert "ada@analyticalengine.org" in recipients
    assert any("New editorial inquiry" in str(m["subject"]) for m in messages)


def test_contact_validation_rejects_short_and_malformed_input(
    client: TestClient,
) -> None:
    short = client.post(
        "/api/v1/contact",
        json={**VALID_CONTACT, "message": "too short"},
    )
    bad_email = client.post(
        "/api/v1/contact", json={**VALID_CONTACT, "email": "nope"}
    )
    missing = client.post("/api/v1/contact", json={"name": "Ada"})

    assert short.status_code == 422
    assert bad_email.status_code == 422
    assert missing.status_code == 422
    assert short.json()["error"]["code"] == "VALIDATION_ERROR"


def test_each_contact_submission_gets_a_unique_reference(
    client: TestClient,
) -> None:
    first = client.post("/api/v1/contact", json=VALID_CONTACT).json()["ticketId"]
    second = client.post("/api/v1/contact", json=VALID_CONTACT).json()["ticketId"]

    assert first != second


def test_signed_in_contact_submission_requires_csrf(
    client: TestClient, signed_in
) -> None:
    without_header = client.post("/api/v1/contact", json=VALID_CONTACT)

    assert without_header.status_code == 403
    assert without_header.json()["error"]["code"] == "CSRF_TOKEN_MISSING"

    accepted = client.post(
        "/api/v1/contact", json=VALID_CONTACT, headers=csrf_headers(client)
    )
    assert accepted.status_code == 201


def test_contact_response_exposes_only_the_reference(client: TestClient) -> None:
    response = client.post(
        "/api/v1/contact",
        json={**VALID_CONTACT, "email": "sender@example.com"},
    )

    assert response.status_code == 201
    assert set(response.json()) == {"ticketId", "message", "createdAt"}


def test_newsletter_and_contact_work_without_auth(client: TestClient) -> None:
    assert "aether_access_token" not in client.cookies
    assert client.post(
        "/api/v1/newsletter/subscribe", json={"email": "anon@example.com"}
    ).status_code == 200
    assert client.post("/api/v1/contact", json=VALID_CONTACT).status_code == 201
