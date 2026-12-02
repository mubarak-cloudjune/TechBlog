"""Root API router.

`/api/v1` is the canonical surface. The same routers are mounted a second time
without the prefix, hidden from the documentation, so the pre-refactor paths
(`/posts`, `/users/me`, ...) keep working while the frontend migrates.
"""

from fastapi import APIRouter

from app.api.v1.endpoints import legacy
from app.api.v1.router import v1_router
from app.core.config import get_settings

settings = get_settings()

api_router = APIRouter()

# Canonical, documented, versioned API.
api_router.include_router(v1_router, prefix=settings.api_v1_prefix)

# Backwards compatibility only - not part of the published contract.
api_router.include_router(v1_router, include_in_schema=False)
api_router.include_router(legacy.router)
