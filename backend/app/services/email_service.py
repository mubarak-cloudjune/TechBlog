"""Email delivery for one-time codes.

Phase 2 ships a **development adapter** only. It writes each message to
`<dev_mail_dir>/outbox.jsonl` so the codes can be read locally, and never writes
the code itself to the application log (logs are shipped; a mailbox is not).

Swapping in a real provider (SMTP, SES, Resend, ...) means implementing
`EmailSender` and returning it from `get_email_sender()` — nothing else changes.

Secrets policy: the message body contains the code (it must), the log line does
not.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Protocol

from app.core.config import get_settings

logger = logging.getLogger("techblog.email")


class EmailSender(Protocol):
    """Minimal contract every email adapter implements."""

    def send_code(self, *, recipient: str, subject: str, code: str, expires_in_minutes: int) -> None:
        ...

    def send_notification(self, *, recipient: str, subject: str, body: str) -> None:
        ...


class FileEmailSender:
    """Development adapter: append messages to a JSONL outbox on disk."""

    def __init__(self, outbox_path: Path) -> None:
        self.outbox_path = outbox_path

    def send_code(
        self, *, recipient: str, subject: str, code: str, expires_in_minutes: int
    ) -> None:
        message: dict[str, Any] = {
            "createdAt": datetime.now(timezone.utc).isoformat(),
            "to": recipient,
            "from": get_settings().email_from,
            "subject": subject,
            "code": code,
            "expiresInMinutes": expires_in_minutes,
            "body": (
                f"Your Tech Blog code is {code}. "
                f"It expires in {expires_in_minutes} minutes. "
                "If you did not request this, you can ignore this message."
            ),
        }

        self.outbox_path.parent.mkdir(parents=True, exist_ok=True)
        with self.outbox_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(message) + "\n")

        # Never log the code itself; the recipient is enough to trace delivery.
        logger.info(
            "email queued",
            extra={"kind": "email", "recipient_domain": recipient.partition("@")[2]},
        )

    def send_notification(self, *, recipient: str, subject: str, body: str) -> None:
        message: dict[str, Any] = {
            "createdAt": datetime.now(timezone.utc).isoformat(),
            "to": recipient,
            "from": get_settings().email_from,
            "subject": subject,
            "body": body,
        }

        self.outbox_path.parent.mkdir(parents=True, exist_ok=True)
        with self.outbox_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(message) + "\n")

        logger.info(
            "notification queued",
            extra={"kind": "email", "recipient_domain": recipient.partition("@")[2]},
        )


class NullEmailSender:
    """Discards messages (used when no mailbox should be touched)."""

    def send_code(
        self, *, recipient: str, subject: str, code: str, expires_in_minutes: int
    ) -> None:  # pragma: no cover - trivial
        return None

    def send_notification(
        self, *, recipient: str, subject: str, body: str
    ) -> None:  # pragma: no cover - trivial
        return None


@lru_cache
def get_email_sender() -> EmailSender:
    settings = get_settings()

    if settings.email_backend == "null":
        return NullEmailSender()

    return FileEmailSender(Path(settings.dev_mail_dir) / "outbox.jsonl")
