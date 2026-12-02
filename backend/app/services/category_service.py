"""Category rules: editors manage the taxonomy; everybody reads it.

Deletion is refused while any article (draft or published) still references the
category — the foreign key is `RESTRICT`, and the pre-check turns the raw
integrity error into a clear 409 instead of a 500.
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.core.permissions import EDITORIAL_ROLES, require_roles
from app.core.taxonomy import slugify
from app.models.category import Category
from app.models.user import User
from app.repositories.category_repository import CategoryRepository
from app.schemas.category import CategoryCreate, CategoryResponse, CategoryUpdate
from app.services.serializers import category_to_response


class CategoryService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.categories = CategoryRepository(db)

    # -------------------------------------------------------------- discovery
    def list(self) -> list[CategoryResponse]:
        return [
            category_to_response(category, article_count=count)
            for category, count in self.categories.list_with_counts()
        ]

    def get_detail(self, slug: str) -> CategoryResponse:
        category = self.get_by_slug(slug)
        return category_to_response(
            category, article_count=self.categories.count_articles(category.id, published_only=True)
        )

    def get_by_slug(self, slug: str) -> Category:
        category = self.categories.get_by_slug(slug)
        if category is None:
            raise NotFoundError("Category not found")
        return category

    # ----------------------------------------------------------------- writes
    def create(self, payload: CategoryCreate, current_user: User) -> Category:
        require_roles(current_user, EDITORIAL_ROLES, action="manage categories")

        if self.categories.get_by_name(payload.name) is not None:
            raise ConflictError("A category with that name already exists.", code="CATEGORY_EXISTS")

        slug = payload.slug or slugify(payload.name, max_length=150)
        if not slug:
            raise ValidationAppError(
                "The name must contain letters or digits to derive a slug.",
                code="INVALID_SLUG",
            )
        if self.categories.slug_exists(slug):
            raise ConflictError("A category with that slug already exists.", code="SLUG_TAKEN")

        category = self.categories.create(
            name=payload.name, slug=slug, description=payload.description
        )
        self.db.commit()
        self.db.refresh(category)
        return category

    def update(
        self, category_id: uuid.UUID, payload: CategoryUpdate, current_user: User
    ) -> Category:
        require_roles(current_user, EDITORIAL_ROLES, action="manage categories")
        category = self._get_or_404(category_id)
        changes = payload.model_dump(exclude_unset=True)

        new_name = changes.get("name")
        if new_name is not None:
            existing = self.categories.get_by_name(new_name)
            if existing is not None and existing.id != category.id:
                raise ConflictError(
                    "A category with that name already exists.", code="CATEGORY_EXISTS"
                )

        new_slug = changes.get("slug")
        if new_slug is not None and new_slug != category.slug:
            if self.categories.slug_exists(new_slug, exclude_id=category.id):
                raise ConflictError(
                    "A category with that slug already exists.", code="SLUG_TAKEN"
                )

        self.categories.update(category, changes)
        self.db.commit()
        self.db.refresh(category)
        return category

    def delete(self, category_id: uuid.UUID, current_user: User) -> None:
        require_roles(current_user, EDITORIAL_ROLES, action="manage categories")
        category = self._get_or_404(category_id)

        article_count = self.categories.count_articles(category.id)
        if article_count:
            raise ConflictError(
                (
                    f"This category still has {article_count} article(s). "
                    "Move or delete them before deleting the category."
                ),
                code="CATEGORY_IN_USE",
                details={"articleCount": article_count},
            )

        self.categories.delete(category)
        self.db.commit()

    def _get_or_404(self, category_id: uuid.UUID) -> Category:
        category = self.categories.get_by_id(category_id)
        if category is None:
            raise NotFoundError("Category not found")
        return category
