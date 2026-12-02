"""Data access for `User`.

Repositories own SQLAlchemy operations and never commit: the calling service
decides where a transaction starts and ends.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import func, select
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

    # ------------------------------------------------------------- reporting
    def list_paginated(
        self, *, page: int, page_size: int, role: str | None = None
    ) -> tuple[list[User], int]:
        """Read-only account listing for the editorial console.

        Passwords hashes are never serialized by the caller, and this method does
        not expose any mutation path: role changes remain an out-of-band
        operator action (the bootstrap CLI), never a web request.
        """
        stmt = select(User)
        count_stmt = select(func.count()).select_from(User)
        if role:
            stmt = stmt.where(User.role == role)
            count_stmt = count_stmt.where(User.role == role)
        total = int(self.db.scalar(count_stmt) or 0)
        if total == 0:
            return [], 0
        stmt = (
            stmt.order_by(User.joined_at.desc(), User.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(self.db.scalars(stmt)), total

    def count_all(self) -> int:
        return int(self.db.scalar(select(func.count()).select_from(User)) or 0)

    def counts_by_role(self) -> dict[str, int]:
        rows = self.db.execute(
            select(User.role, func.count()).select_from(User).group_by(User.role)
        ).all()
        return {str(role): int(count) for role, count in rows}
