"""Data access for the email-verification and password-reset token tables.

Both tables store only hashes; callers pass `hash_token(code)` output.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.email_verification_token import EmailVerificationToken
from app.models.password_reset_token import PasswordResetToken


class EmailVerificationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self, *, user_id: uuid.UUID, token_hash: str, expires_at: datetime
    ) -> EmailVerificationToken:
        token = EmailVerificationToken(
            user_id=user_id, token_hash=token_hash, expires_at=expires_at
        )
        self.db.add(token)
        self.db.flush()
        return token

    def get_by_hash(self, token_hash: str) -> EmailVerificationToken | None:
        return self.db.scalars(
            select(EmailVerificationToken).where(
                EmailVerificationToken.token_hash == token_hash
            )
        ).first()

    def latest_for_user(self, user_id: uuid.UUID) -> EmailVerificationToken | None:
        return self.db.scalars(
            select(EmailVerificationToken)
            .where(
                EmailVerificationToken.user_id == user_id,
                EmailVerificationToken.used_at.is_(None),
            )
            .order_by(EmailVerificationToken.created_at.desc())
        ).first()

    def invalidate_active(self, user_id: uuid.UUID) -> int:
        """Mark every outstanding code as used so only the newest one works."""
        result = self.db.execute(
            update(EmailVerificationToken)
            .where(
                EmailVerificationToken.user_id == user_id,
                EmailVerificationToken.used_at.is_(None),
            )
            .values(used_at=datetime.now(timezone.utc))
        )
        self.db.flush()
        return int(result.rowcount or 0)


class PasswordResetRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self, *, user_id: uuid.UUID, otp_hash: str, expires_at: datetime
    ) -> PasswordResetToken:
        token = PasswordResetToken(
            user_id=user_id, otp_hash=otp_hash, expires_at=expires_at
        )
        self.db.add(token)
        self.db.flush()
        return token

    def get_by_id(self, token_id: uuid.UUID) -> PasswordResetToken | None:
        return self.db.get(PasswordResetToken, token_id)

    def latest_for_user(self, user_id: uuid.UUID) -> PasswordResetToken | None:
        return self.db.scalars(
            select(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user_id,
                PasswordResetToken.used_at.is_(None),
            )
            .order_by(PasswordResetToken.created_at.desc())
        ).first()

    def invalidate_active(self, user_id: uuid.UUID) -> int:
        result = self.db.execute(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user_id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=datetime.now(timezone.utc))
        )
        self.db.flush()
        return int(result.rowcount or 0)
