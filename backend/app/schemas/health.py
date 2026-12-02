"""Health and readiness schemas.

Readiness reports a status word only: no host, port, username or DSN is ever
returned to the client.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ServiceInfo(BaseModel):
    message: str = Field(..., examples=["Aether Journal API is running!"])
    service: str = Field(..., examples=["aether-journal-api"])
    version: str = Field(..., examples=["1.0.0"])


class HealthResponse(BaseModel):
    status: Literal["healthy"] = "healthy"
    service: str = Field(..., examples=["aether-journal-api"])
    version: str = Field(..., examples=["1.0.0"])


class ReadinessResponse(BaseModel):
    status: Literal["ready", "degraded"] = Field(..., examples=["ready"])
    service: str = Field(..., examples=["aether-journal-api"])
    version: str = Field(..., examples=["1.0.0"])
    database: Literal["up", "down"] = Field(..., examples=["up"])
