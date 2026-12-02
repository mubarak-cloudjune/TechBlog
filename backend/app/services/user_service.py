"""User account management: profile updates and session listing/revocation.

Credential handling (signup, sign-in, tokens) lives in `AuthService`; this service
owns everything a signed-in reader can change about their own account.
"""

from __future__ import annotations

import logging
import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.models.auth_session import AuthSession
from app.models.user import User
from app.repositories.auth_session_repository import AuthSessionRepository
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserUpdateRequest

logger = logging.getLogger("techblog.users")


class UserService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.sessions = AuthSessionRepository(db)

    def update_profile(self, user: User, payload: UserUpdateRequest) -> User:
        """Apply the whitelisted profile fields; protected fields are unreachable.

        The schema rejects unknown keys, so `role`, `emailVerified` and `id` never
        reach this method. `exclude_unset` keeps a partial PATCH partial.
        """
        changes = payload.model_dump(exclude_unset=True, exclude_none=True)

        username = changes.get("username")
        if username and username != user.username:
            existing = self.users.get_by_username(username)
            if existing is not None and existing.id != user.id:
                raise ConflictError("Username already exists", code="USERNAME_TAKEN")

        if not changes:
            return user

        try:
            updated = self.users.update(user, changes)
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise ConflictError("Username already exists", code="USERNAME_TAKEN") from None

        return updated

    def list_sessions(self, user: User) -> list[AuthSession]:
        return self.sessions.list_active(user.id)

    def revoke_session(self, user: User, session_id: uuid.UUID) -> None:
        """Revoke a session owned by `user`; another user's id yields 404.

        Returning 404 (rather than 403) avoids confirming that an unknown session
        id exists at all, and keeps ownership checks uniform with the rest of the
        API.
        """
        session = self.sessions.get_owned(session_id, user.id)
        if session is None:
            raise NotFoundError("Session not found")
        if session.revoked_at is None:
            self.sessions.revoke(session)
            self.db.commit()

    def get_user_by_id(self, user_id: uuid.UUID) -> User | None:
        return self.users.get_by_id(user_id)
