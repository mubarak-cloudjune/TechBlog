"""Shared schema building blocks."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    code: str = Field(..., examples=["RESOURCE_NOT_FOUND"])
    message: str = Field(..., examples=["The requested resource was not found."])
    details: Any | None = Field(default=None, description="Optional field-level details.")


class ErrorResponse(BaseModel):
    """Standard error envelope returned by every failing endpoint."""

    error: ErrorDetail
    message: str = Field(
        ...,
        description="Mirror of error.message, kept for existing clients.",
    )


class MessageResponse(BaseModel):
    message: str


class DeleteResponse(BaseModel):
    message: str
    post_id: int
