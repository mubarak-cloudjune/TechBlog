"""Reader dashboard contract.

Every number is a live database count. Embedded lists are deliberately small
(see the endpoint documentation) so the dashboard is a fixed handful of queries
rather than an N+1 walk.
"""

from __future__ import annotations

import uuid

from pydantic import Field

from app.schemas.article import ArticleResponse
from app.schemas.author import AuthorResponse
from app.schemas.base import CamelModel
from app.schemas.reading_history import ReadingHistoryEntryResponse
from app.schemas.topic import TopicResponse


class DashboardUser(CamelModel):
    id: uuid.UUID
    name: str
    email: str


class DashboardStats(CamelModel):
    bookmarks_count: int = Field(..., ge=0)
    liked_articles_count: int = Field(..., ge=0)
    articles_read_count: int = Field(..., ge=0, description="Distinct articles in reading history.")
    completed_articles_count: int = Field(..., ge=0)
    followed_authors_count: int = Field(..., ge=0)
    followed_topics_count: int = Field(..., ge=0)


class DashboardResponse(CamelModel):
    user: DashboardUser
    stats: DashboardStats
    recently_read: list[ReadingHistoryEntryResponse] = Field(default_factory=list)
    recent_bookmarks: list[ArticleResponse] = Field(default_factory=list)
    followed_authors: list[AuthorResponse] = Field(default_factory=list)
    followed_topics: list[TopicResponse] = Field(default_factory=list)
