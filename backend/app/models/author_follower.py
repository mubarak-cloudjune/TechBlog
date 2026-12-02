"""Author follow relationships (table `author_followers`).

Composite primary key: a reader follows an author at most once. `followersCount`
exposed by the author API is derived from this table, never stored on `authors`.
"""

from __future__ import annotations

from sqlalchemy import Column, DateTime, ForeignKey, Index, Table, Uuid, func

from app.database.base import Base

author_followers = Table(
    "author_followers",
    Base.metadata,
    Column(
        "user_id",
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "author_id",
        Uuid(as_uuid=True),
        ForeignKey("authors.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "created_at",
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    ),
    Index("ix_author_followers_author_id", "author_id"),
    Index("ix_author_followers_user_created_at", "user_id", "created_at"),
)
