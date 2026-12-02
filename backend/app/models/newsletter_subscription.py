"""Newsletter subscriptions (table `newsletter_subscriptions`).

One row per email address. An address is never hard-deleted on unsubscribe, so
re-subscribing is a state change rather than a new identity and duplicate
handling stays obvious: the unique email is the backstop, and the service treats
a repeat subscribe as success.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class NewsletterSubscription(Base):
    __tablename__ = "newsletter_subscriptions"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    # Emails are normalised (trimmed, lower-cased) before they reach this column.
    email: Mapped[str] = mapped_column(
        String(320), unique=True, index=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    unsubscribed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    @property
    def is_active(self) -> bool:
        return self.unsubscribed_at is None

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<NewsletterSubscription email={self.email!r} active={self.is_active}>"
