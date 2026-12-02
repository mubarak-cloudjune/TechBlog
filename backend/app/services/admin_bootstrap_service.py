"""Development-only administrator bootstrap.

There is deliberately **no public endpoint** that can grant an elevated role.
Production signup always creates `reader` accounts (see `AuthService.register`),
so an administrator has to be established out-of-band by an operator with
database access. This module is that out-of-band path and is intentionally
small, auditable and idempotent.

It is wrapped by `python -m app.cli.bootstrap_admin`. The service is also called
directly by the test suite, which is why it lives here rather than in the CLI.

Safety rules
------------
* Production is always refused. Staging requires an explicit opt-in.
* Credentials are never hardcoded: a new account needs a caller-supplied
  password, hashed with Argon2 before it reaches the database.
* Running the command twice promotes the same account instead of creating a
  duplicate, and does not reset an existing password.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import ValidationAppError
from app.core.permissions import ROLE_ADMIN
from app.core.security import hash_password
from app.core.taxonomy import slugify
from app.models.author import Author
from app.models.user import User
from app.repositories.author_repository import AuthorRepository
from app.repositories.user_repository import UserRepository
from app.schemas.user import build_initials

DEFAULT_AUTHOR_ROLE = "Editor in Chief"


@dataclass(frozen=True)
class AdminBootstrapResult:
    """Non-secret summary of what the bootstrap did."""

    user_id: str
    email: str
    created: bool
    promoted: bool
    author_profile_created: bool
    author_slug: str | None


def _ensure_environment_allows_bootstrap(settings: Settings, *, allow_staging: bool) -> None:
    if settings.environment == "production":
        raise RuntimeError(
            "Refusing to bootstrap an administrator in production. "
            "Use a controlled, audited operator procedure instead."
        )
    if settings.environment == "staging" and not allow_staging:
        raise RuntimeError(
            "Refusing to bootstrap an administrator in staging without --allow-staging."
        )


def _unique_author_slug(authors: AuthorRepository, name: str) -> str:
    base = slugify(name, max_length=150) or "author"
    candidate = base
    suffix = 1
    while authors.slug_exists(candidate):
        suffix += 1
        tail = f"-{suffix}"
        candidate = f"{base[: 150 - len(tail)]}{tail}"
        if suffix > 100:  # pragma: no cover - defensive
            raise ValidationAppError("Could not generate a unique author slug.")
    return candidate


def bootstrap_admin(
    db: Session,
    *,
    email: str,
    name: str | None = None,
    password: str | None = None,
    create_author_profile: bool = True,
    allow_staging: bool = False,
    settings: Settings | None = None,
) -> AdminBootstrapResult:
    """Create or promote an administrator and optionally claim an author profile.

    The caller owns the transaction: this function flushes but does not commit.
    """
    settings = settings or get_settings()
    _ensure_environment_allows_bootstrap(settings, allow_staging=allow_staging)

    normalised_email = email.strip().lower()
    if not normalised_email:
        raise ValidationAppError("An email address is required.")

    users = UserRepository(db)
    authors = AuthorRepository(db)

    user = users.get_by_email(normalised_email)
    created = False
    promoted = False

    if user is None:
        if not name or not name.strip():
            raise ValidationAppError("A name is required when creating a new administrator.")
        if not password:
            raise ValidationAppError("A password is required when creating a new administrator.")
        if len(password) < settings.password_min_length:
            raise ValidationAppError(
                f"The password must be at least {settings.password_min_length} characters."
            )

        user = users.create(
            name=name.strip(),
            email=normalised_email,
            hashed_password=hash_password(password),
            role=ROLE_ADMIN,
            email_verified=True,
        )
        created = True
    else:
        changed = False
        if user.role != ROLE_ADMIN:
            user.role = ROLE_ADMIN
            changed = True
            promoted = True
        if not user.is_active:
            user.is_active = True
            changed = True
        # A bootstrapped administrator must be able to sign in immediately.
        if not user.email_verified:
            user.email_verified = True
            changed = True
        if changed:
            users.update(user, {})

    author_created = False
    author_slug: str | None = None
    if create_author_profile:
        author = authors.get_by_user_id(user.id)
        if author is None:
            display_name = (name or user.name).strip() or user.name
            author_slug = _unique_author_slug(authors, display_name)
            author = authors.create(
                user_id=user.id,
                slug=author_slug,
                name=display_name,
                initials=build_initials(display_name),
                role=DEFAULT_AUTHOR_ROLE,
                affiliation="TechBlog Editorial",
                bio="",
                social_links={},
            )
            author_created = True
        else:
            author_slug = author.slug

    db.flush()

    return AdminBootstrapResult(
        user_id=str(user.id),
        email=user.email,
        created=created,
        promoted=promoted,
        author_profile_created=author_created,
        author_slug=author_slug,
    )


def current_author_profile(db: Session, user: User) -> Author | None:
    """The caller's author profile, if one is linked to their account."""
    return AuthorRepository(db).get_by_user_id(user.id)
