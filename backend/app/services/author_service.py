"""Author profile rules.

Two ways a profile comes into being:

* **self-service onboarding** — a user whose role is `author` (or higher) claims
  their own profile; the `user_id` is forced to their account, so they can never
  attach a profile to somebody else;
* **editorial creation** — an editor/admin creates a profile with no account at
  all (a guest contributor) or links one explicitly.

The unique `authors.user_id` column is the backstop against a second profile for
the same account; the service also checks first so the caller gets a clean 409.
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.core.permissions import (
    ROLE_AUTHOR,
    ROLE_READER,
    WRITING_ROLES,
    ensure_can_manage_author,
    is_editorial,
    require_roles,
)
from app.core.taxonomy import slugify
from app.models.author import Author
from app.models.user import User
from app.repositories.author_repository import AuthorRepository
from app.schemas.author import AuthorCreate, AuthorResponse, AuthorUpdate
from app.services.serializers import author_to_response


def derive_initials(name: str) -> str:
    """`Sameen Shaw` -> `SS`, `Ada` -> `AD`."""
    words = [word for word in name.split() if word]
    if len(words) >= 2:
        return (words[0][0] + words[1][0]).upper()
    return (name[:2] or "?").upper()


class AuthorService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.authors = AuthorRepository(db)

    # -------------------------------------------------------------- discovery
    def list(
        self, *, page: int, page_size: int, search: str | None = None
    ) -> tuple[list[AuthorResponse], int]:
        rows, total = self.authors.list_with_stats(page=page, page_size=page_size, search=search)
        return (
            [
                author_to_response(
                    author,
                    articles_count=articles,
                    total_reads=reads,
                    followers_count=followers,
                )
                for author, articles, reads, followers in rows
            ],
            total,
        )

    def get_detail(self, slug: str) -> AuthorResponse:
        author = self.get_by_slug(slug)
        articles_count, total_reads, followers_count = self.authors.stats(author.id)
        return author_to_response(
            author,
            articles_count=articles_count,
            total_reads=total_reads,
            followers_count=followers_count,
        )

    def get_model(self, author_id: uuid.UUID) -> Author:
        author = self.authors.get_by_id(author_id)
        if author is None:
            raise NotFoundError("Author not found")
        return author

    def ensure_me(self, current_user: User) -> Author:
        """Ensure the authenticated user has an author profile and author role."""
        if current_user.role == ROLE_READER:
            current_user.role = ROLE_AUTHOR
            self.db.add(current_user)

        existing = self.authors.get_by_user_id(current_user.id)
        if existing is not None:
            self.db.commit()
            return existing

        slug = self._assign_slug(None, current_user.name or "author")
        author = self.authors.create(
            user_id=current_user.id,
            slug=slug,
            name=current_user.name,
            initials=derive_initials(current_user.name),
            role="Contributor",
            affiliation=None,
            bio=current_user.bio or "",
            avatar_url=None,
            social_links={},
        )
        self.db.commit()
        return author

    # ----------------------------------------------------------------- create
    def create(self, payload: AuthorCreate, current_user: User) -> Author:
        if is_editorial(current_user):
            user_id = payload.user_id
        else:
            require_roles(current_user, WRITING_ROLES, action="create an author profile")
            if payload.user_id is not None and payload.user_id != current_user.id:
                raise ValidationAppError(
                    "You can only create an author profile for your own account.",
                    code="AUTHOR_OWNERSHIP_FORBIDDEN",
                    status_code=403,
                )
            # Self-service onboarding always links the caller's own account.
            user_id = current_user.id

        if user_id is not None:
            if self.db.get(User, user_id) is None:
                raise ValidationAppError(
                    "The selected user does not exist.",
                    code="UNKNOWN_USER",
                    details=[{"field": "userId", "message": "No such account."}],
                )
            if self.authors.get_by_user_id(user_id) is not None:
                raise ConflictError(
                    "An author profile is already linked to this account.",
                    code="AUTHOR_ALREADY_LINKED",
                )

        slug = self._assign_slug(payload.slug, payload.name)

        author = self.authors.create(
            user_id=user_id,
            slug=slug,
            name=payload.name,
            initials=payload.initials or derive_initials(payload.name),
            role=payload.role,
            affiliation=payload.affiliation,
            bio=payload.bio or "",
            avatar_url=payload.avatar_url,
            social_links=payload.socials.as_dict() if payload.socials else {},
        )
        self.db.commit()
        return author

    # ----------------------------------------------------------------- update
    def update(self, author_id: uuid.UUID, payload: AuthorUpdate, current_user: User) -> Author:
        author = self.get_model(author_id)
        ensure_can_manage_author(author.user_id, current_user)

        changes = payload.model_dump(exclude_unset=True)

        new_slug = changes.pop("slug", None)
        if new_slug is not None and new_slug != author.slug:
            if self.authors.slug_exists(new_slug, exclude_id=author.id):
                raise ConflictError("That author slug is already in use.", code="SLUG_TAKEN")
            author.slug = new_slug

        socials = changes.pop("socials", None)
        if socials is not None:
            author.social_links = socials.as_dict() if socials else {}

        new_name = changes.pop("name", None)
        if new_name is not None:
            author.name = new_name
            # Keep the avatar monogram in sync unless it was set explicitly.
            if "initials" not in changes or changes.get("initials") is None:
                changes.pop("initials", None)
                author.initials = derive_initials(new_name)

        for field, value in changes.items():
            setattr(author, field, value)

        self.authors.update(author, {})
        self.db.commit()
        self.db.refresh(author)
        return author

    # ---------------------------------------------------------------- helpers
    def get_by_slug(self, slug: str) -> Author:
        author = self.authors.get_by_slug(slug)
        if author is None:
            raise NotFoundError("Author not found")
        return author

    def _assign_slug(self, requested: str | None, name: str) -> str:
        if requested:
            if self.authors.slug_exists(requested):
                raise ConflictError("That author slug is already in use.", code="SLUG_TAKEN")
            return requested

        base = slugify(name, max_length=150)
        if not base:
            raise ValidationAppError(
                "The name must contain letters or digits to derive a slug.",
                code="INVALID_SLUG",
            )
        candidate = base
        suffix = 1
        while self.authors.slug_exists(candidate):
            suffix += 1
            if suffix > 100:
                raise ConflictError("Could not generate a unique author slug.", code="SLUG_TAKEN")
            tail = f"-{suffix}"
            candidate = f"{base[: 150 - len(tail)]}{tail}"
        return candidate
