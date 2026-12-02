"""System endpoints: service banner and health probes.

These live outside the versioned prefix on purpose: orchestrators and load
balancers probe a stable path that never changes when the API version does.
"""

from __future__ import annotations

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.dependencies import HealthServiceDep
from app.core.config import get_settings
from app.database.connection import engine
from app.schemas.health import HealthResponse, ReadinessResponse, ServiceInfo

router = APIRouter(tags=["System"])

settings = get_settings()


@router.get(
    "/",
    response_model=ServiceInfo,
    summary="Service banner",
    description="Confirms that the Aether Journal API process is running.",
    responses={200: {"description": "The API is running."}},
)
def service_info() -> ServiceInfo:
    return ServiceInfo(
        message="Aether Journal API is running!",
        service=settings.service_name,
        version=settings.app_version,
    )


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Liveness probe",
    description=(
        "Reports that the application process is alive. It performs no I/O, so it "
        "stays fast and never fails because of the database."
    ),
    responses={200: {"description": "The service is healthy."}},
)
def health() -> HealthResponse:
    return HealthResponse(
        status="healthy",
        service=settings.service_name,
        version=settings.app_version,
    )


@router.get(
    "/health/ready",
    response_model=ReadinessResponse,
    summary="Readiness probe",
    description=(
        "Verifies that the application can reach PostgreSQL. Returns 503 with the "
        "same body shape when the database is unreachable. No connection details "
        "are exposed."
    ),
    responses={
        200: {"description": "The service and its database are ready."},
        503: {"model": ReadinessResponse, "description": "The database is unreachable."},
    },
)
def readiness(health_service: HealthServiceDep) -> ReadinessResponse | JSONResponse:
    database_up = health_service.database_is_reachable()
    payload = ReadinessResponse(
        status="ready" if database_up else "degraded",
        service=settings.service_name,
        version=settings.app_version,
        database="up" if database_up else "down",
    )

    if not database_up:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=payload.model_dump(),
        )

    return payload


# --- Legacy (pre-refactor) diagnostic, hidden from the OpenAPI schema ---------
@router.get("/db-test", include_in_schema=False)
def legacy_database_test() -> dict[str, object]:
    with engine.connect() as connection:
        value = connection.execute(text("SELECT 1")).scalar()

    return {"database": "Connected successfully!", "test_result": value}
