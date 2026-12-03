"""Article business rules: creation, discovery, editing and the publishing workflow.

Workflow
--------
::

    draft ──submit-review──▶ in_review ──publish──▶ published ──archive──▶ archived
      │                        │                       │                    │
      └────────publish─────────┘                       └────publish─────────┘  (re-publish
                                                                               restores the
                                                                               original date)

`status` is never accepted from a generic PATCH payload (the schema rejects the
field). Every state change goes through a dedicated, permission-checked method.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.core.exceptions import AuthorizationError, ConflictError, NotFoundError, ValidationAppError
from app.core.permissions import (
    EDITORIAL_ROLES,
    WRITING_ROLES,
    ensure_can_edit_article,
    is_editorial,
    owns_article,
    require_roles,
)
from app.core.taxonomy import slugify
from app.models.article import Article, ArticleStatus
from app.models.author import Author
from app.models.category import Category
from app.models.tag import Tag
from app.models.user import User
from app.repositories.article_repository import ArticleRepository, SortKey
from app.repositories.author_repository import AuthorRepository
from app.repositories.category_repository import CategoryRepository
from app.repositories.tag_repository import TagRepository
from app.schemas.article import ArticleCreate, ArticleUpdate
from app.services.embedding_service import ArticleEmbeddingService
from app.services.serializers import article_to_response, estimate_reading_time


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ArticleService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.articles = ArticleRepository(db)
        self.authors = AuthorRepository(db)
        self.categories = CategoryRepository(db)
        self.tags = TagRepository(db)

    # ------------------------------------------------------------- discovery
    def list(
        self,
        *,
        page: int,
        page_size: int,
        sort: SortKey = "latest",
        category: str | None = None,
        tag: str | None = None,
        author_id: uuid.UUID | None = None,
        author_slug: str | None = None,
        search: str | None = None,
        featured: bool | None = None,
        include_unpublished: bool = False,
        statuses: list[str] | None = None,
    ) -> tuple[list[Article], int]:
        return self.articles.list_paginated(
            page=page,
            page_size=page_size,
            published_only=not include_unpublished,
            sort=sort,
            category=category,
            tag=tag,
            author_id=author_id,
            author_slug=author_slug,
            search=search,
            featured=featured,
            statuses=statuses,
        )

    def list_owned(
        self,
        current_user: User,
        *,
        page: int,
        page_size: int,
        statuses: list[str] | None = None,
    ) -> tuple[list[Article], int]:
        """Studio listing: the caller's own work, or every article for editorial.

        Authors only ever see their own rows. Editors/admins get the whole
        workspace so they can find submissions waiting for review.
        """
        if is_editorial(current_user):
            return self.articles.list_paginated(
                page=page,
                page_size=page_size,
                published_only=False,
                sort="updated",
                statuses=statuses,
            )

        author = self.authors.get_by_user_id(current_user.id)
        if author is None:
            return [], 0

        return self.articles.list_paginated(
            page=page,
            page_size=page_size,
            published_only=False,
            sort="updated",
            author_id=author.id,
            statuses=statuses,
        )

    def get_by_id(self, article_id: uuid.UUID, viewer: User | None) -> Article:
        """Load one article for the studio editor, enforcing preview visibility."""
        article = self._get_or_404(article_id)
        if article.status != ArticleStatus.PUBLISHED.value:
            if not (is_editorial(viewer) or owns_article(article, viewer)):
                raise NotFoundError("Article not found")
        return article

    def list_mine(
        self,
        current_user: User,
        *,
        page: int,
        page_size: int,
        sort: SortKey = "latest",
        status: str | None = None,
    ) -> tuple[list[Article], int]:
        author = self.authors.get_by_user_id(current_user.id)
        if author is None:
            return [], 0
        statuses = [status] if status else None
        return self.articles.list_paginated(
            page=page,
            page_size=page_size,
            published_only=False,
            author_id=author.id,
            sort=sort,
            statuses=statuses,
        )

    def get_by_slug(self, slug: str, viewer: User | None) -> Article:
        article = self.articles.get_by_slug(slug)
        if article is None:
            raise NotFoundError("Article not found")
        if article.status != ArticleStatus.PUBLISHED.value:
            # Unpublished work is visible to editors/admins and to the author
            # who owns it; to everybody else it must look nonexistent.
            if not (is_editorial(viewer) or owns_article(article, viewer)):
                raise NotFoundError("Article not found")
        return article

    def list_for_author(
        self, *, current_user: User, page: int, page_size: int
    ) -> tuple[list[Article], int]:
        require_roles(current_user, WRITING_ROLES, action="view authoring articles")
        author_id = None
        if not is_editorial(current_user):
            author = self.authors.get_by_user_id(current_user.id)
            if author is None:
                return [], 0
            author_id = author.id
        return self.articles.list_paginated(
            page=page,
            page_size=page_size,
            published_only=False,
            author_id=author_id,
        )

    def trending(self, *, limit: int = 6) -> list[tuple[Article, int]]:
        return [(article, rank) for rank, article in enumerate(self.articles.trending(limit=limit), start=1)]

    # ---------------------------------------------------------------- create
    def create(self, payload: ArticleCreate, current_user: User) -> Article:
        require_roles(current_user, WRITING_ROLES, action="create articles")

        author = self._resolve_author_for_create(payload, current_user)
        category = self._resolve_category(payload.category)
        tags = self._resolve_tags(payload.tags)

        if payload.is_featured and not is_editorial(current_user):
            raise ValidationAppError(
                "Only editors and administrators can feature an article.",
                code="FEATURED_FORBIDDEN",
            )

        slug = self._assign_slug(payload.slug, payload.title)
        sections = [section.model_dump(by_alias=True) for section in payload.sections]

        article = self.articles.create(
            slug=slug,
            title=payload.title,
            subtitle=payload.subtitle,
            excerpt=payload.excerpt,
            category_id=category.id,
            author_id=author.id,
            sections=sections,
            cover_illustration=payload.cover_illustration,
            status=payload.status,
            reading_time_minutes=payload.reading_time_minutes
            or estimate_reading_time(sections),
            is_featured=bool(payload.is_featured) if is_editorial(current_user) else False,
            published_at=None,
            tags=tags,
        )
        self.db.commit()
        return self._reload(article.id)

    # ---------------------------------------------------------------- update
    def update(self, article_id: uuid.UUID, payload: ArticleUpdate, current_user: User) -> Article:
        article = self._get_or_404(article_id)
        ensure_can_edit_article(article, current_user)

        # Nested models are handled explicitly below: `model_dump` would turn the
        # sections into dicts and lose the validated structure.
        changes = payload.model_dump(exclude_unset=True, exclude={"sections"})

        if "is_featured" in changes:
            if not is_editorial(current_user):
                raise ValidationAppError(
                    "Only editors and administrators can feature an article.",
                    code="FEATURED_FORBIDDEN",
                )
            article.is_featured = bool(changes.pop("is_featured"))

        category_slug = changes.pop("category", None)
        if category_slug is not None:
            article.category = self._resolve_category(category_slug)
            article.category_id = article.category.id

        tag_names = changes.pop("tags", None)
        if tag_names is not None:
            article.tags = self._resolve_tags(tag_names)

        sections = payload.sections if "sections" in payload.model_fields_set else None
        if sections is not None:
            article.sections = [section.model_dump(by_alias=True) for section in sections]
            if "reading_time_minutes" not in changes and payload.reading_time_minutes is None:
                article.reading_time_minutes = estimate_reading_time(article.sections)

        new_slug = changes.pop("slug", None)
        if new_slug is not None and new_slug != article.slug:
            if self.articles.slug_exists(new_slug, exclude_id=article.id):
                raise ConflictError("That slug is already in use.", code="SLUG_TAKEN")
            article.slug = new_slug

        # Only the fields the client actually sent are touched, so a partial
        # patch never nulls out the rest of the article.
        for field, value in changes.items():
            setattr(article, field, value)

        self.articles.update(article, {})  # flush + updated_at refresh
        self.db.commit()
        self._refresh_embedding(article)
        return self._reload(article.id)

    # ---------------------------------------------------------------- delete
    def delete(self, article_id: uuid.UUID, current_user: User) -> dict[str, object]:
        """Archive published/in-review work; hard-delete drafts and archived rows."""
        article = self._get_or_404(article_id)
        ensure_can_edit_article(article, current_user)

        status = article.status
        if status in (ArticleStatus.PUBLISHED.value, ArticleStatus.IN_REVIEW.value):
            article.status = ArticleStatus.ARCHIVED.value
            article.is_featured = False
            self.articles.update(article, {})
            self.db.commit()
            self._refresh_embedding(article)
            return {"id": article.id, "archived": True, "status": article.status}

        article_id_value = article.id
        self.articles.delete(article)
        self.db.commit()
        return {"id": article_id_value, "archived": False, "status": None}

    # -------------------------------------------------------------- workflow
    def submit_review(self, article_id: uuid.UUID, current_user: User) -> Article:
        article = self._get_or_404(article_id)
        ensure_can_edit_article(article, current_user)
        if article.status != ArticleStatus.DRAFT.value:
            raise ConflictError(
                "Only draft articles can be submitted for review.",
                code="INVALID_STATUS_TRANSITION",
                details={"from": article.status, "to": ArticleStatus.IN_REVIEW.value},
            )
        article.status = ArticleStatus.IN_REVIEW.value
        self.articles.update(article, {})
        self.db.commit()
        return self._reload(article.id)

    def publish(self, article_id: uuid.UUID, current_user: User) -> Article:
        article = self._get_or_404(article_id)
        if not (is_editorial(current_user) or owns_article(article, current_user)):
            raise AuthorizationError(
                "You do not have permission to publish this article.",
                code="PERMISSION_DENIED",
            )
        if article.status == ArticleStatus.PUBLISHED.value:
            raise ConflictError(
                "Article is already published.",
                code="INVALID_STATUS_TRANSITION",
                details={"from": article.status},
            )
        if article.status not in (
            ArticleStatus.DRAFT.value,
            ArticleStatus.IN_REVIEW.value,
            ArticleStatus.ARCHIVED.value,
        ):
            raise ConflictError(
                "Article cannot be published from its current status.",
                code="INVALID_STATUS_TRANSITION",
                details={"from": article.status, "to": ArticleStatus.PUBLISHED.value},
            )

        article.status = ArticleStatus.PUBLISHED.value
        if article.published_at is None:
            article.published_at = _utcnow()
        self.articles.update(article, {})
        self.db.commit()
        self._refresh_embedding(article)
        return self._reload(article.id)

    def archive(self, article_id: uuid.UUID, current_user: User) -> Article:
        require_roles(current_user, EDITORIAL_ROLES, action="archive articles")
        article = self._get_or_404(article_id)
        if article.status not in (
            ArticleStatus.PUBLISHED.value,
            ArticleStatus.IN_REVIEW.value,
        ):
            raise ConflictError(
                "Only published or in-review articles can be archived.",
                code="INVALID_STATUS_TRANSITION",
                details={"from": article.status, "to": ArticleStatus.ARCHIVED.value},
            )
        article.status = ArticleStatus.ARCHIVED.value
        article.is_featured = False
        self.articles.update(article, {})
        self.db.commit()
        self._refresh_embedding(article)
        return self._reload(article.id)

    # --------------------------------------------------------------- helpers
    def _refresh_embedding(self, article: Article) -> None:
        ArticleEmbeddingService(self.db).refresh_article(article)

    def _get_or_404(self, article_id: uuid.UUID) -> Article:
        article = self.articles.get_by_id(article_id)
        if article is None:
            raise NotFoundError("Article not found")
        return article

    def _reload(self, article_id: uuid.UUID) -> Article:
        """Re-read with relationships loaded so the response needs no lazy I/O."""
        article = self.articles.get_by_id(article_id)
        if article is None:  # pragma: no cover - deleted between flush and read
            raise NotFoundError("Article not found")
        return article

    def _resolve_author_for_create(self, payload: ArticleCreate, user: User) -> Author:
        if payload.author_id is not None:
            if not is_editorial(user):
                raise ValidationAppError(
                    "Only editors and administrators can publish on behalf of another author.",
                    code="AUTHOR_OVERRIDE_FORBIDDEN",
                )
            author = self.authors.get_by_id(payload.author_id)
            if author is None:
                raise ValidationAppError(
                    "The selected author does not exist.",
                    code="UNKNOWN_AUTHOR",
                    details=[{"field": "authorId", "message": "No such author profile."}],
                )
            return author

        author = self.authors.get_by_user_id(user.id)
        if author is None:
            raise ValidationAppError(
                "Create an author profile before writing, or ask an editor to publish on your behalf.",
                code="AUTHOR_PROFILE_REQUIRED",
                status_code=403,
            )
        return author

    def _resolve_category(self, slug: str) -> Category:
        category = self.categories.get_by_slug(slug)
        if category is None:
            raise ValidationAppError(
                f"Unknown category '{slug}'.",
                code="UNKNOWN_CATEGORY",
                details=[{"field": "category", "message": "No such category."}],
            )
        return category

    def _resolve_tags(self, names: list[str]) -> list[Tag]:
        tags, missing = self.tags.resolve_many(names)
        if missing:
            raise ValidationAppError(
                "Unknown tags: " + ", ".join(sorted(missing)),
                code="UNKNOWN_TAGS",
                details=[{"field": "tags", "message": f"Unknown tag '{name}'."} for name in missing],
            )
        return tags

    def _assign_slug(self, requested: str | None, title: str) -> str:
        if requested:
            if self.articles.slug_exists(requested):
                raise ConflictError("That slug is already in use.", code="SLUG_TAKEN")
            return requested

        base = slugify(title, max_length=200)
        if not base:
            raise ValidationAppError(
                "The title must contain letters or digits to derive a slug.",
                code="INVALID_SLUG",
            )
        candidate = base
        suffix = 1
        while self.articles.slug_exists(candidate):
            suffix += 1
            if suffix > 100:
                raise ConflictError("Could not generate a unique slug.", code="SLUG_TAKEN")
            tail = f"-{suffix}"
            candidate = f"{base[: 200 - len(tail)]}{tail}"
        return candidate


__all__ = ["ArticleService", "article_to_response"]
