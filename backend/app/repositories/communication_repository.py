"""Persistence for newsletter subscriptions and contact submissions."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.contact_message import ContactMessage
from app.models.newsletter_subscription import NewsletterSubscription


class NewsletterRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_email(self, email: str) -> NewsletterSubscription | None:
        return self.db.scalar(
            select(NewsletterSubscription).where(
                NewsletterSubscription.email == email
            )
        )

    def create(self, email: str) -> NewsletterSubscription:
        subscription = NewsletterSubscription(email=email)
        self.db.add(subscription)
        self.db.flush()
        return subscription


class ContactRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_reference(self, reference: str) -> ContactMessage | None:
        return self.db.scalar(
            select(ContactMessage).where(ContactMessage.reference == reference)
        )

    def create(self, **fields: object) -> ContactMessage:
        message = ContactMessage(**fields)  # type: ignore[arg-type]
        self.db.add(message)
        self.db.flush()
        return message
