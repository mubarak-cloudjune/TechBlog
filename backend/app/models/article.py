"""Article entity (table `articles`) with JSONB sections.

`status` is a small closed enum the service layer owns; clients cannot set it
through a generic patch (see `ArticleService`). Only `published` rows are ever
visible to anonymous readers.

`search_vector` is maintained by a PostgreSQL trigger created in the Phase 3
migration (title + subtitle + excerpt), with a GIN index on it. It is never
written from Python; on SQLite the column is inert and the repository falls back
to `ILIKE`.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base
from app.database.types import JsonType, SearchVectorType
from app.models.tag import article_tags

if TYPE_CHECKING:  # pragma: no cover - typing only
    from app.models.author import Author
    from app.models.category import Category
    from app.models.tag import Tag


class ArticleStatus(str, Enum):
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    PUBLISHED = "published"
    ARCHIVED = "archived"


#: Statuses that may be reached through `POST /articles` (the rest need the
#: publishing workflow).
CREATABLE_STATUSES = frozenset({ArticleStatus.DRAFT, ArticleStatus.IN_REVIEW})


class Article(Base):
    __tablename__ = "articles"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    slug: Mapped[str] = mapped_column(String(200), unique=True, index=True, nullable=False)

    title: Mapped[str] = mapped_column(String(250), nullable=False)
    subtitle: Mapped[str | None] = mapped_column(String(300), nullable=True)
    excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)

    # RESTRICT: a category or author that still owns articles cannot be deleted,
    # so published content is never silently removed as a side effect.
    category_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("categories.id", ondelete="RESTRICT"),
        nullable=False,
    )
    author_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("authors.id", ondelete="RESTRICT"),
        nullable=False,
    )

    # Structured article body: list[{id, heading, paragraphs, callout?, codeBlock?}]
    sections: Mapped[list[dict[str, Any]]] = mapped_column(JsonType, nullable=False)

    cover_illustration: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default=ArticleStatus.DRAFT.value,
        server_default=ArticleStatus.DRAFT.value,
    )

    reading_time_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    views_count: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default="0"
    )
    likes_count: Mapped[int] = mapped_column(
        BigInteger, nullable=False, default=0, server_default="0"
    )
    is_featured: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )

    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Populated by the PostgreSQL trigger in the Phase 3 migration.
    search_vector: Mapped[str | None] = mapped_column(SearchVectorType, nullable=True)

    category: Mapped["Category"] = relationship("Category", back_populates="articles")
    author: Mapped["Author"] = relationship("Author", back_populates="articles")
    tags: Mapped[list["Tag"]] = relationship(
        "Tag", secondary=article_tags, back_populates="articles"
    )

    __table_args__ = (
        Index("ix_articles_status_published_at", "status", "published_at"),
        Index("ix_articles_category_published_at", "category_id", "published_at"),
        Index("ix_articles_author_published_at", "author_id", "published_at"),
        Index("ix_articles_views_count", "views_count"),
        Index(
            "ix_articles_search_vector",
            "search_vector",
            postgresql_using="gin",
        ),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<Article slug={self.slug!r} status={self.status!r}>"
