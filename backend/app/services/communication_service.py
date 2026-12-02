"""Newsletter subscriptions and editorial contact submissions.

Both flows are public, idempotent where it matters, and keep their own
persistence:

* **Newsletter** — one row per normalised email. Subscribing twice is a success
  (`alreadySubscribed: true`); unsubscribing marks the row inactive instead of
  deleting it, and re-subscribing reactivates the same row. Unknown unsubscribe
  addresses answer generically, so the endpoint cannot be used to enumerate
  subscribers.
* **Contact** — the message is committed before any email is attempted, so a
  mailbox failure cannot lose it. A short reference (`TB-XXXXXX`) is returned
  to the reader and used in the notification subject.
"""

from __future__ import annotations

import logging
import secrets
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.contact_message import ContactMessage
from app.models.newsletter_subscription import NewsletterSubscription
from app.repositories.communication_repository import (
    ContactRepository,
    NewsletterRepository,
)
from app.schemas.communication import (
    ContactRequest,
    ContactResponse,
    NewsletterSubscribeRequest,
    NewsletterSubscribeResponse,
    NewsletterUnsubscribeRequest,
    NewsletterUnsubscribeResponse,
)
from app.services.email_service import EmailSender, get_email_sender

logger = logging.getLogger("techblog.communication")

SUBSCRIBED_MESSAGE = "You are subscribed to the Tech Blog dispatch."
ALREADY_SUBSCRIBED_MESSAGE = "This address is already subscribed to the Tech Blog dispatch."
UNSUBSCRIBED_MESSAGE = "This address is no longer subscribed to the Tech Blog dispatch."


def normalise_email(email: str) -> str:
    """Emails are compared and stored lower-cased so `A@x` == `a@x`."""
    return email.strip().lower()


class CommunicationService:
    def __init__(self, db: Session, email_sender: EmailSender | None = None) -> None:
        self.db = db
        self.newsletter = NewsletterRepository(db)
        self.contacts = ContactRepository(db)
        self.email = email_sender or get_email_sender()

    # --- Newsletter -------------------------------------------------------

    def subscribe(self, payload: NewsletterSubscribeRequest) -> NewsletterSubscribeResponse:
        email = normalise_email(str(payload.email))
        existing = self.newsletter.get_by_email(email)
        already = existing is not None and existing.is_active

        if existing is None:
            subscription = self.newsletter.create(email)
        elif not existing.is_active:
            existing.unsubscribed_at = None
            existing.updated_at = datetime.now(timezone.utc)
            subscription = existing
        else:
            subscription = existing

        self.db.commit()

        if not already:
            self._notify(
                recipient=email,
                subject="Welcome to the Tech Blog dispatch",
                body=(
                    "You are on the list for the Sunday Systems Dispatch. "
                    "One deep-dive essay a week, no trackers. "
                    "Reply to this message to unsubscribe."
                ),
            )

        return NewsletterSubscribeResponse(
            email=subscription.email,
            subscribed=True,
            already_subscribed=already,
            message=ALREADY_SUBSCRIBED_MESSAGE if already else SUBSCRIBED_MESSAGE,
        )

    def unsubscribe(
        self, payload: NewsletterUnsubscribeRequest
    ) -> NewsletterUnsubscribeResponse:
        email = normalise_email(str(payload.email))
        existing = self.newsletter.get_by_email(email)
        was_subscribed = existing is not None and existing.is_active

        if existing is not None:
            existing.unsubscribed_at = datetime.now(timezone.utc)
            existing.updated_at = datetime.now(timezone.utc)
            self.db.commit()

        return NewsletterUnsubscribeResponse(
            email=email,
            unsubscribed=True,
            was_subscribed=was_subscribed,
            message=UNSUBSCRIBED_MESSAGE,
        )

    def is_subscribed(self, email: str) -> bool:
        """Used by tests and future profile integrations."""
        subscription = self.newsletter.get_by_email(normalise_email(email))
        return subscription is not None and subscription.is_active

    # --- Contact ----------------------------------------------------------

    def submit_contact(self, payload: ContactRequest) -> ContactResponse:
        message = self.contacts.create(
            reference=self._new_reference(),
            name=payload.name.strip(),
            email=normalise_email(str(payload.email)),
            subject=payload.subject.strip(),
            message=payload.message.strip(),
        )
        # Persist first: the reader's message must survive a mail outage.
        self.db.commit()
        self.db.refresh(message)

        ticket_id = message.reference
        self._notify(
            recipient=get_settings().contact_inbox,
            subject=f"[Tech Blog] New editorial inquiry {ticket_id}",
            body=(
                f"Reference: {ticket_id}\n"
                f"From: {message.name} <{message.email}>\n"
                f"Subject: {message.subject}\n\n{message.message}\n"
            ),
        )
        self._notify(
            recipient=message.email,
            subject=f"We received your Tech Blog inquiry ({ticket_id})",
            body=(
                f"Hi {message.name},\n\n"
                "Our editorial desk has your message and will reply within four "
                f"business days. Your reference is {ticket_id}.\n\n"
                "— Tech Blog editorial desk"
            ),
        )

        created_at = message.created_at or datetime.now(timezone.utc)
        return ContactResponse(
            ticket_id=ticket_id,
            message=(
                f"Your message was received. Our editorial desk will reply within "
                f"four business days. Reference #{ticket_id}."
            ),
            created_at=created_at.isoformat(),
        )

    # --- Helpers ----------------------------------------------------------

    def _new_reference(self) -> str:
        for _ in range(5):
            reference = f"TB-{secrets.token_hex(3).upper()}"
            if self.contacts.get_by_reference(reference) is None:
                return reference
        return f"TB-{secrets.token_hex(6).upper()}"  # pragma: no cover - collision guard

    def _notify(self, *, recipient: str, subject: str, body: str) -> None:
        """Best-effort notification: a sent message must not fail the request."""
        try:
            self.email.send_notification(
                recipient=recipient, subject=subject, body=body
            )
        except Exception:  # pragma: no cover - adapter failure is logged, not raised
            logger.exception("notification email failed for %s", subject)


def subscription_or_none(
    db: Session, email: str
) -> NewsletterSubscription | None:
    return NewsletterRepository(db).get_by_email(normalise_email(email))


def contact_or_none(db: Session, reference: str) -> ContactMessage | None:
    return ContactRepository(db).get_by_reference(reference)
