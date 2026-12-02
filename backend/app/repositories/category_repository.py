"""Data access for categories."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.models.article import Article, ArticleStatus
from app.models.category import Category


class CategoryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, category_id: uuid.UUID) -> Category | None:
        return self.db.get(Category, category_id)

    def get_by_slug(self, slug: str) -> Category | None:
        return self.db.scalars(select(Category).where(Category.slug == slug)).first()

    def get_by_name(self, name: str) -> Category | None:
        return self.db.scalars(
            select(Category).where(func.lower(Category.name) == name.lower())
        ).first()

    def slug_exists(self, slug: str, *, exclude_id: uuid.UUID | None = None) -> bool:
        stmt = select(Category.id).where(Category.slug == slug)
        if exclude_id is not None:
            stmt = stmt.where(Category.id != exclude_id)
        return self.db.scalar(stmt) is not None

    def list_with_counts(self) -> list[tuple[Category, int]]:
        stmt = (
            select(Category, func.count(Article.id).label("article_count"))
            .outerjoin(
                Article,
                and_(
                    Article.category_id == Category.id,
                    Article.status == ArticleStatus.PUBLISHED.value,
                ),
            )
            .group_by(Category.id)
            .order_by(Category.name.asc())
        )
        return [(row[0], int(row[1] or 0)) for row in self.db.execute(stmt).all()]

    def count_all(self) -> int:
        return int(self.db.scalar(select(func.count()).select_from(Category)) or 0)

    def count_articles(self, category_id: uuid.UUID, *, published_only: bool = False) -> int:
        stmt = select(func.count()).select_from(Article).where(Article.category_id == category_id)
        if published_only:
            stmt = stmt.where(Article.status == ArticleStatus.PUBLISHED.value)
        return int(self.db.scalar(stmt) or 0)

    def create(self, **fields: Any) -> Category:
        category = Category(**fields)
        self.db.add(category)
        self.db.flush()
        return category

    def update(self, category: Category, changes: dict[str, Any]) -> Category:
        for field, value in changes.items():
            setattr(category, field, value)
        self.db.flush()
        return category

    def delete(self, category: Category) -> None:
        self.db.delete(category)
        self.db.flush()
