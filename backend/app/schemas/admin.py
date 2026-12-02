"""Editorial administration contracts.

The administration surface is deliberately read-mostly. It exposes aggregate
counts, a safe user summary (never a password hash) and the review queue. All
writes continue to go through the existing article, category and tag endpoints,
so permission rules are never duplicated.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import Field

from app.schemas.article import ArticleResponse
from app.schemas.base import CamelModel


class AdminUserSummary(CamelModel):
    id: uuid.UUID
    name: str
    email: str
    role: str
    email_verified: bool
    is_active: bool
    joined_at: datetime


class AdminUserListResponse(CamelModel):
    items: list[AdminUserSummary]
    total: int
    page: int
    page_size: int
    total_pages: int


class AdminOverviewResponse(CamelModel):
    users_total: int = Field(..., ge=0)
    users_by_role: dict[str, int] = Field(default_factory=dict)
    authors_total: int = Field(..., ge=0)
    articles_total: int = Field(..., ge=0)
    articles_by_status: dict[str, int] = Field(default_factory=dict)
    categories_total: int = Field(..., ge=0)
    tags_total: int = Field(..., ge=0)
    review_queue: list[ArticleResponse] = Field(default_factory=list)
    recent_users: list[AdminUserSummary] = Field(default_factory=list)
