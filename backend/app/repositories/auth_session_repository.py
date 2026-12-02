"""Data access for `AuthSession`.

Token values never appear in this module: callers pass the SHA-256 hash produced
by `app.core.security.hash_token`.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.auth_session import AuthSession


class AuthSessionRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        *,
        user_id: uuid.UUID,
        refresh_token_hash: str,
        expires_at: datetime,
        user_agent: str | None,
        ip_address: str | None,
    ) -> AuthSession:
        session = AuthSession(
            user_id=user_id,
            refresh_token_hash=refresh_token_hash,
            expires_at=expires_at,
            user_agent=user_agent,
            ip_address=ip_address,
        )
        self.db.add(session)
        self.db.flush()
        self.db.refresh(session)
        return session

    def get_by_token_hash(self, token_hash: str) -> AuthSession | None:
        return self.db.scalars(
            select(AuthSession).where(AuthSession.refresh_token_hash == token_hash)
        ).first()

    def get_owned(self, session_id: uuid.UUID, user_id: uuid.UUID) -> AuthSession | None:
        return self.db.scalars(
            select(AuthSession).where(
                AuthSession.id == session_id, AuthSession.user_id == user_id
            )
        ).first()

    def list_active(self, user_id: uuid.UUID) -> list[AuthSession]:
        now = datetime.now(timezone.utc)
        return list(
            self.db.scalars(
                select(AuthSession)
                .where(
                    AuthSession.user_id == user_id,
                    AuthSession.revoked_at.is_(None),
                    AuthSession.expires_at > now,
                )
                .order_by(AuthSession.created_at.desc())
            )
        )

    def revoke(self, session: AuthSession, *, when: datetime | None = None) -> None:
        session.revoked_at = when or datetime.now(timezone.utc)
        self.db.flush()

    def touch(self, session: AuthSession) -> None:
        session.last_used_at = datetime.now(timezone.utc)
        self.db.flush()

    def revoke_all(self, user_id: uuid.UUID) -> int:
        """Revoke every still-active session for a user; returns how many changed."""
        result = self.db.execute(
            update(AuthSession)
            .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=datetime.now(timezone.utc))
        )
        self.db.flush()
        return int(result.rowcount or 0)

    def delete_expired(self, *, before: datetime) -> int:
        """Housekeeping hook for expired sessions (called by tooling, not requests)."""
        result = self.db.execute(
            select(AuthSession).where(AuthSession.expires_at < before)
        )
        rows = list(result.scalars())
        for row in rows:
            self.db.delete(row)
        self.db.flush()
        return len(rows)
