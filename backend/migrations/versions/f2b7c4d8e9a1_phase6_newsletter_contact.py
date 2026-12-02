"""phase 6 newsletter and contact persistence

Adds the two public communication tables the frontend previously mocked:

* `newsletter_subscriptions` — one row per normalised email, unique index on
  `email`, and `unsubscribed_at` so unsubscribing is a state change rather than
  a delete (re-subscribing reactivates the same row);
* `contact_messages` — persisted editorial inquiries with a unique,
  human-readable `reference` (returned to the reader as `ticketId`).

No existing table, row or column is touched; downgrade drops only these two
tables.

Revision ID: f2b7c4d8e9a1
Revises: e5b8d2f4a1c6
Create Date: 2026-12-02 13:10:00.000000
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "f2b7c4d8e9a1"
down_revision: Union[str, Sequence[str], None] = "e5b8d2f4a1c6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "newsletter_subscriptions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("unsubscribed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_newsletter_subscriptions_email",
        "newsletter_subscriptions",
        ["email"],
        unique=True,
    )

    op.create_table(
        "contact_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("reference", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("subject", sa.String(length=200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_contact_messages_reference",
        "contact_messages",
        ["reference"],
        unique=True,
    )
    op.create_index("ix_contact_messages_email", "contact_messages", ["email"])


def downgrade() -> None:
    op.drop_index("ix_contact_messages_email", table_name="contact_messages")
    op.drop_index("ix_contact_messages_reference", table_name="contact_messages")
    op.drop_table("contact_messages")

    op.drop_index(
        "ix_newsletter_subscriptions_email", table_name="newsletter_subscriptions"
    )
    op.drop_table("newsletter_subscriptions")
