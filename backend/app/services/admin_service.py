"""Read-only administration queries for editors and administrators.

This service answers "what is happening in the publication?" without adding a
second source of truth. Counts come from the existing repositories and the
review queue reuses the article repository, so the writer workspace and the
editorial console always agree.

Role checks live here (not in the router) and are the same `EDITORIAL_ROLES`
used by publishing and taxonomy management.
"""

from __future__ import annotations

import math

from sqlalchemy.orm import Session

from app.core.permissions import EDITORIAL_ROLES, require_roles
from app.models.article import ArticleStatus
from app.models.user import User
from app.repositories.article_repository import ArticleRepository
from app.repositories.author_repository import AuthorRepository
from app.repositories.category_repository import CategoryRepository
from app.repositories.tag_repository import TagRepository
from app.repositories.user_repository import UserRepository
from app.schemas.admin import (
    AdminOverviewResponse,
    AdminUserListResponse,
    AdminUserSummary,
)
from app.services.serializers import article_to_response

#: Enough for an at-a-glance dashboard; the full queue is paginated separately.
REVIEW_PREVIEW_SIZE = 6
RECENT_USER_PREVIEW_SIZE = 5


def _user_summary(user: User) -> AdminUserSummary:
    """Copy only fields the editorial console is allowed to display."""
    return AdminUserSummary(
        id=user.id,
        name=user.name,
        email=user.email,
        role=user.role,
        email_verified=user.email_verified,
        is_active=user.is_active,
        joined_at=user.joined_at,
    )


class AdminService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.authors = AuthorRepository(db)
        self.articles = ArticleRepository(db)
        self.categories = CategoryRepository(db)
        self.tags = TagRepository(db)

    def overview(self, current_user: User) -> AdminOverviewResponse:
        require_roles(
            current_user, EDITORIAL_ROLES, action="view the administration overview"
        )

        review_items, _ = self.articles.list_paginated(
            page=1,
            page_size=REVIEW_PREVIEW_SIZE,
            published_only=False,
            statuses=[ArticleStatus.IN_REVIEW.value],
            sort="updated",
        )
        recent_users, _ = self.users.list_paginated(
            page=1, page_size=RECENT_USER_PREVIEW_SIZE
        )

        status_counts = self.articles.counts_by_status()
        # Always expose every workflow state so the UI can render stable cards.
        articles_by_status = {
            status.value: status_counts.get(status.value, 0)
            for status in ArticleStatus
        }

        return AdminOverviewResponse(
            users_total=self.users.count_all(),
            users_by_role=self.users.counts_by_role(),
            authors_total=self.authors.count_all(),
            articles_total=self.articles.count_all(),
            articles_by_status=articles_by_status,
            categories_total=self.categories.count_all(),
            tags_total=self.tags.count_all(),
            review_queue=[article_to_response(article) for article in review_items],
            recent_users=[_user_summary(user) for user in recent_users],
        )

    def list_users(
        self,
        current_user: User,
        *,
        page: int,
        page_size: int,
        role: str | None = None,
    ) -> AdminUserListResponse:
        require_roles(current_user, EDITORIAL_ROLES, action="view users")
        users, total = self.users.list_paginated(
            page=page, page_size=page_size, role=role
        )
        return AdminUserListResponse(
            items=[_user_summary(user) for user in users],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=math.ceil(total / page_size) if total else 0,
        )
