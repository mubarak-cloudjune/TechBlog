"""Tag rules.

Tags are labels, not content: deleting one detaches it from its articles
(`ON DELETE CASCADE` on `article_tags`) without touching the articles themselves.
Only editors and admins may create, rename or delete tags.
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.core.permissions import EDITORIAL_ROLES, require_roles
from app.core.taxonomy import slugify
from app.models.tag import Tag
from app.models.user import User
from app.repositories.tag_repository import TagRepository
from app.schemas.tag import TagCreate, TagResponse, TagUpdate
from app.services.serializers import tag_to_response


class TagService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.tags = TagRepository(db)

    # -------------------------------------------------------------- discovery
    def list(self) -> list[TagResponse]:
        return [
            tag_to_response(tag, article_count=count)
            for tag, count in self.tags.list_with_counts()
        ]

    def get_detail(self, slug: str) -> TagResponse:
        return tag_to_response(self.get_by_slug(slug))

    def get_by_slug(self, slug: str) -> Tag:
        tag = self.tags.get_by_slug(slug)
        if tag is None:
            raise NotFoundError("Tag not found")
        return tag

    # ----------------------------------------------------------------- writes
    def create(self, payload: TagCreate, current_user: User) -> Tag:
        require_roles(current_user, EDITORIAL_ROLES, action="manage tags")

        if self.tags.name_exists(payload.name):
            raise ConflictError("A tag with that name already exists.", code="TAG_EXISTS")

        slug = payload.slug or slugify(payload.name, max_length=150)
        if not slug:
            raise ValidationAppError(
                "The name must contain letters or digits to derive a slug.",
                code="INVALID_SLUG",
            )
        if self.tags.slug_exists(slug):
            raise ConflictError("A tag with that slug already exists.", code="SLUG_TAKEN")

        tag = self.tags.create(name=payload.name, slug=slug)
        self.db.commit()
        self.db.refresh(tag)
        return tag

    def update(self, tag_id: uuid.UUID, payload: TagUpdate, current_user: User) -> Tag:
        require_roles(current_user, EDITORIAL_ROLES, action="manage tags")
        tag = self._get_or_404(tag_id)
        changes = payload.model_dump(exclude_unset=True)

        new_name = changes.get("name")
        if new_name is not None and self.tags.name_exists(new_name, exclude_id=tag.id):
            raise ConflictError("A tag with that name already exists.", code="TAG_EXISTS")

        new_slug = changes.get("slug")
        if new_slug is not None and new_slug != tag.slug:
            if self.tags.slug_exists(new_slug, exclude_id=tag.id):
                raise ConflictError("A tag with that slug already exists.", code="SLUG_TAKEN")

        self.tags.update(tag, changes)
        self.db.commit()
        self.db.refresh(tag)
        return tag

    def delete(self, tag_id: uuid.UUID, current_user: User) -> None:
        require_roles(current_user, EDITORIAL_ROLES, action="manage tags")
        tag = self._get_or_404(tag_id)
        self.tags.delete(tag)
        self.db.commit()

    def _get_or_404(self, tag_id: uuid.UUID) -> Tag:
        tag = self.tags.get_by_id(tag_id)
        if tag is None:
            raise NotFoundError("Tag not found")
        return tag
