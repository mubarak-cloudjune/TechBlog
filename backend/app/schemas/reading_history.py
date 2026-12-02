"""Reading history and progress contracts.

The entry shape extends the frontend's `ReadingHistoryEntry`
(`articleId`, `progressPercent`, `completed`, `lastReadAt`) with the full
article payload, so a history list can render cards without a second request.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import Field, field_validator, model_validator

from app.schemas.article import ArticleResponse
from app.schemas.base import CamelModel


class ReadingProgressRequest(CamelModel):
    model_config = CamelModel.model_config | {"extra": "forbid"}  # type: ignore[assignment]

    progress_percent: float = Field(
        ..., ge=0, le=100, examples=[65], description="How much of the article was read (0–100)."
    )
    completed: bool = Field(
        default=False,
        description="Set true when the reader reaches the end; 100% implies completed.",
    )

    @field_validator("progress_percent")
    @classmethod
    def _finite(cls, value: float) -> float:
        if value != value or value in (float("inf"), float("-inf")):  # NaN / inf
            raise ValueError("progressPercent must be a finite number")
        return round(value, 2)

    @model_validator(mode="after")
    def _complete_at_hundred(self) -> "ReadingProgressRequest":
        if self.progress_percent >= 100:
            self.completed = True
        return self


class ReadingHistoryEntryResponse(CamelModel):
    article_id: uuid.UUID
    progress_percent: float = Field(..., ge=0, le=100)
    completed: bool
    last_read_at: datetime
    article: ArticleResponse


class ReadingHistoryListResponse(CamelModel):
    items: list[ReadingHistoryEntryResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class ClearHistoryResponse(CamelModel):
    message: str = Field(..., examples=["Reading history cleared"])
    deleted: int = Field(..., ge=0, description="Number of history rows removed.")
