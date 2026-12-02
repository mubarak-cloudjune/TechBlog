"""Role and ownership rules.

Every authorization decision in the API is funnelled through this module so the
rules are auditable in one place. Roles come from the server-side `users.role`
column — never from a request header, body or query parameter.

Roles
-----
``reader``   default for new accounts; may read published content.
``author``   may create and edit their **own** articles (needs an author profile).
``editor``   may review, publish, archive and manage taxonomy.
``admin``    everything an editor can do.

Author *profiles* (`authors` table) are separate from these login roles: an
editor can publish on behalf of a contributor who has no account at all.
"""

from __future__ import annotations

import uuid
from typing import Final

from app.core.exceptions import AuthorizationError, NotFoundError
from app.models.article import Article
from app.models.user import User

ROLE_READER: Final = "reader"
ROLE_AUTHOR: Final = "author"
ROLE_EDITOR: Final = "editor"
ROLE_ADMIN: Final = "admin"

ALL_ROLES: Final = frozenset({ROLE_READER, ROLE_AUTHOR, ROLE_EDITOR, ROLE_ADMIN})
#: Roles allowed to create or edit articles.
WRITING_ROLES: Final = frozenset({ROLE_AUTHOR, ROLE_EDITOR, ROLE_ADMIN})
#: Roles allowed to publish, archive, feature or manage taxonomy.
EDITORIAL_ROLES: Final = frozenset({ROLE_EDITOR, ROLE_ADMIN})


def has_role(user: User | None, roles: frozenset[str]) -> bool:
    return bool(user is not None and user.role in roles)


def is_editorial(user: User | None) -> bool:
    """Editors and admins share the same publishing powers in Phase 3."""
    return has_role(user, EDITORIAL_ROLES)


def require_roles(user: User, roles: frozenset[str], *, action: str = "perform this action") -> None:
    """Raise 403 unless `user` holds one of `roles`."""
    if user.role not in roles:
        raise AuthorizationError(
            f"You do not have permission to {action}.",
            code="PERMISSION_DENIED",
            details={"requiredRoles": sorted(roles), "currentRole": user.role},
        )


def ensure_owner(
    resource_author_id: uuid.UUID, current_user: User, *, resource: str = "Resource"
) -> None:
    """Raise `NotFoundError` unless `current_user` owns the resource.

    Used by the Phase 1 post endpoints: a non-owner receives 404 rather than 403
    so the API does not confirm that a private resource exists.
    """
    if resource_author_id != current_user.id:
        raise NotFoundError(f"{resource} not found")


def owns_article(article: Article, user: User | None) -> bool:
    """True when the article's author profile belongs to `user`."""
    if user is None or article.author is None:
        return False
    return article.author.user_id == user.id


def ensure_can_edit_article(article: Article, user: User) -> None:
    """Owning authors may edit their own work; editors and admins may edit any."""
    if is_editorial(user) or owns_article(article, user):
        return
    raise AuthorizationError(
        "You do not have permission to modify this article.",
        code="NOT_ARTICLE_OWNER",
    )


def ensure_can_manage_author(author_user_id: uuid.UUID | None, user: User) -> None:
    """Editors manage any profile; an author may manage only their own."""
    if is_editorial(user) or (author_user_id is not None and author_user_id == user.id):
        return
    raise AuthorizationError(
        "You do not have permission to modify this author profile.",
        code="PERMISSION_DENIED",
    )
