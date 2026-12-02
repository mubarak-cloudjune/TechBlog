"""Data access for tags."""

from __future__ import annotations

import uuid
from typing import Any, Iterable

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.taxonomy import slugify
from app.models.article import Article, ArticleStatus
from app.models.tag import Tag, article_tags


class TagRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, tag_id: uuid.UUID) -> Tag | None:
        return self.db.get(Tag, tag_id)

    def get_by_slug(self, slug: str) -> Tag | None:
        return self.db.scalars(select(Tag).where(Tag.slug == slug)).first()

    def slug_exists(self, slug: str, *, exclude_id: uuid.UUID | None = None) -> bool:
        stmt = select(Tag.id).where(Tag.slug == slug)
        if exclude_id is not None:
            stmt = stmt.where(Tag.id != exclude_id)
        return self.db.scalar(stmt) is not None

    def name_exists(self, name: str, *, exclude_id: uuid.UUID | None = None) -> bool:
        stmt = select(Tag.id).where(func.lower(Tag.name) == name.lower())
        if exclude_id is not None:
            stmt = stmt.where(Tag.id != exclude_id)
        return self.db.scalar(stmt) is not None

    def resolve_many(self, values: Iterable[str]) -> tuple[list[Tag], list[str]]:
        """Map tag names or slugs to rows, preserving the caller's order.

        Unknown values are returned (not created) so the caller can reject the
        payload: article writers may only attach existing tags.
        """
        requested = [value.strip() for value in values if value.strip()]
        if not requested:
            return [], []

        slugs = {slugify(value, max_length=150) for value in requested}
        lowered = {value.lower() for value in requested}
        rows = list(
            self.db.scalars(
                select(Tag).where(or_(Tag.slug.in_(slugs), func.lower(Tag.name).in_(lowered)))
            )
        )

        by_slug = {tag.slug: tag for tag in rows}
        by_name = {tag.name.lower(): tag for tag in rows}

        found: list[Tag] = []
        missing: list[str] = []
        for value in requested:
            tag = by_name.get(value.lower()) or by_slug.get(slugify(value, max_length=150))
            if tag is None:
                missing.append(value)
            elif tag not in found:
                found.append(tag)
        return found, missing

    def list_with_counts(self) -> list[tuple[Tag, int]]:
        stmt = (
            # Count published articles only: the Article join is filtered in its
            # ON clause, so counting the tag link itself would include drafts.
            select(Tag, func.count(Article.id).label("article_count"))
            .outerjoin(
                article_tags,
                article_tags.c.tag_id == Tag.id,
            )
            .outerjoin(
                Article,
                and_(
                    Article.id == article_tags.c.article_id,
                    Article.status == ArticleStatus.PUBLISHED.value,
                ),
            )
            .group_by(Tag.id)
            .order_by(Tag.name.asc())
        )
        return [(row[0], int(row[1] or 0)) for row in self.db.execute(stmt).all()]

    def count_all(self) -> int:
        return int(self.db.scalar(select(func.count()).select_from(Tag)) or 0)

    def create(self, **fields: Any) -> Tag:
        tag = Tag(**fields)
        self.db.add(tag)
        self.db.flush()
        return tag

    def update(self, tag: Tag, changes: dict[str, Any]) -> Tag:
        for field, value in changes.items():
            setattr(tag, field, value)
        self.db.flush()
        return tag

    def delete(self, tag: Tag) -> None:
        self.db.delete(tag)
        self.db.flush()
