"""Article likes (table `likes`).

The class is named `ArticleLike` to avoid confusion with SQLAlchemy's `LIKE`
operator, but the table is the specified `likes`.

`articles.likes_count` is a denormalised counter that is **recomputed from this
table** inside the same transaction as every like/unlike (see
`LikeRepository.recount`). Clients never write it.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, UniqueConstraint, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

if TYPE_CHECKING:  # pragma: no cover - typing only
    from app.models.article import Article


class ArticleLike(Base):
    __tablename__ = "likes"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    article_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("articles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    article: Mapped["Article"] = relationship("Article")

    __table_args__ = (
        UniqueConstraint("user_id", "article_id", name="uq_likes_user_article"),
        Index("ix_likes_user_created_at", "user_id", "created_at"),
    )

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<Like user={self.user_id} article={self.article_id}>"
