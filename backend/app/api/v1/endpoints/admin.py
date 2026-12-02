"""Read-only editorial administration.

Everything here is gated by `EDITORIAL_ROLES` (editor or admin). The console can
see the publication's health, the people who have accounts and the in-review
queue; mutations still use the article and taxonomy endpoints, which apply the
same role checks and ownership rules.

No endpoint in this module can change a user's role. Administrator creation is
an explicit operator action (`python -m app.cli.bootstrap_admin`).
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.api.dependencies import AdminServiceDep, CurrentUser
from app.api.v1.endpoints.common import PAGE, PAGE_SIZE
from app.api.v1.endpoints.docs import AUTH_REQUIRED, FORBIDDEN, VALIDATION
from app.schemas.admin import AdminOverviewResponse, AdminUserListResponse

router = APIRouter(prefix="/admin", tags=["Administration"])

_UserRole = Literal["reader", "author", "editor", "admin"]


@router.get(
    "/overview",
    response_model=AdminOverviewResponse,
    summary="Read the editorial overview",
    description=(
        "Aggregate publication health for editors and administrators: account "
        "counts by role, article counts by workflow status and taxonomy totals, "
        "plus a preview of the in-review queue and the newest accounts.\n\n"
        "**Authorization:** editor or admin only. Readers receive 403."
    ),
    responses={
        200: {"description": "Publication health and recent activity."},
        401: AUTH_REQUIRED,
        403: FORBIDDEN,
    },
)
def read_admin_overview(
    current_user: CurrentUser,
    admin_service: AdminServiceDep,
) -> AdminOverviewResponse:
    return admin_service.overview(current_user)


@router.get(
    "/users",
    response_model=AdminUserListResponse,
    summary="List accounts",
    description=(
        "Paginated, read-only account directory for editorial staff. Returns "
        "name, email, role, verification and join date — never a password hash "
        "or session token. Role changes are intentionally not exposed over HTTP.\n\n"
        "**Authorization:** editor or admin only."
    ),
    responses={
        200: {"description": "A page of accounts."},
        401: AUTH_REQUIRED,
        403: FORBIDDEN,
        422: VALIDATION,
    },
)
def list_admin_users(
    current_user: CurrentUser,
    admin_service: AdminServiceDep,
    page: PAGE = 1,
    page_size: PAGE_SIZE = 20,
    role: Annotated[
        _UserRole | None,
        Query(description="Filter by account role."),
    ] = None,
) -> AdminUserListResponse:
    return admin_service.list_users(
        current_user,
        page=page,
        page_size=page_size,
        role=role,
    )
