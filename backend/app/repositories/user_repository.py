"""Data access for `User`.

Repositories own SQLAlchemy operations and never commit: the calling service
decides where a transaction starts and ends.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        return self.db.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        return self.db.scalars(
            select(User).where(User.email == email.strip().lower())
        ).first()

    def get_by_username(self, username: str) -> User | None:
        return self.db.scalars(
            select(User).where(User.username == username.strip())
        ).first()

    def create(
        self,
        *,
        name: str,
        email: str,
        hashed_password: str,
        username: str | None = None,
        role: str = "reader",
        email_verified: bool = False,
    ) -> User:
        user = User(
            name=name,
            username=username,
            email=email.strip().lower(),
            hashed_password=hashed_password,
            role=role,
            email_verified=email_verified,
        )
        self.db.add(user)
        self.db.flush()
        self.db.refresh(user)
        return user

    def update(self, user: User, changes: dict[str, Any]) -> User:
        for field, value in changes.items():
            setattr(user, field, value)
        self.db.flush()
        self.db.refresh(user)
        return user
