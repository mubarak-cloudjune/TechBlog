"""Cookie helpers.

All authentication state travels in HttpOnly cookies so no token is ever
reachable from JavaScript, `localStorage` or `sessionStorage`. The CSRF cookie is
the single exception: it must be readable by the SPA to echo the value back in a
header (the double-submit pattern), and it grants nothing on its own.
"""

from __future__ import annotations

from fastapi import Response

from app.core.config import Settings, get_settings


def set_access_cookie(response: Response, token: str, settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    response.set_cookie(
        key=settings.access_cookie_name,
        value=token,
        max_age=settings.access_token_expire_seconds,
        expires=settings.access_token_expire_seconds,
        path="/",
        domain=settings.cookie_domain,
        httponly=True,
        secure=settings.secure_cookies,
        samesite=settings.cookie_samesite,
    )


def set_refresh_cookie(response: Response, token: str, settings: Settings | None = None) -> None:
    """Scope the refresh cookie to the auth endpoints only.

    It therefore never travels with ordinary API calls, which narrows its
    exposure to exactly the endpoint that consumes it.
    """
    settings = settings or get_settings()
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=token,
        max_age=settings.refresh_token_expire_seconds,
        expires=settings.refresh_token_expire_seconds,
        path=settings.refresh_cookie_path,
        domain=settings.cookie_domain,
        httponly=True,
        secure=settings.secure_cookies,
        samesite=settings.cookie_samesite,
    )


def set_csrf_cookie(response: Response, token: str, settings: Settings | None = None) -> None:
    """Expose the CSRF token to the SPA (readable, but useless without the session)."""
    settings = settings or get_settings()
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=token,
        max_age=settings.refresh_token_expire_seconds,
        expires=settings.refresh_token_expire_seconds,
        path="/",
        domain=settings.cookie_domain,
        httponly=False,
        secure=settings.secure_cookies,
        samesite=settings.cookie_samesite,
    )


def set_auth_cookies(
    response: Response,
    *,
    access_token: str,
    refresh_token: str,
    csrf_token: str,
    settings: Settings | None = None,
) -> None:
    """Set every cookie required by a signed-in browser session."""
    settings = settings or get_settings()
    set_access_cookie(response, access_token, settings)
    set_refresh_cookie(response, refresh_token, settings)
    set_csrf_cookie(response, csrf_token, settings)


def clear_auth_cookies(response: Response, settings: Settings | None = None) -> None:
    """Expire the session cookies.

    `delete_cookie` must repeat the same `path`/`domain`/`samesite`/`secure`
    attributes used when the cookie was created, otherwise the browser keeps it.
    """
    settings = settings or get_settings()

    response.delete_cookie(
        key=settings.access_cookie_name,
        path="/",
        domain=settings.cookie_domain,
        secure=settings.secure_cookies,
        httponly=True,
        samesite=settings.cookie_samesite,
    )
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path=settings.refresh_cookie_path,
        domain=settings.cookie_domain,
        secure=settings.secure_cookies,
        httponly=True,
        samesite=settings.cookie_samesite,
    )
    response.delete_cookie(
        key=settings.csrf_cookie_name,
        path="/",
        domain=settings.cookie_domain,
        secure=settings.secure_cookies,
        httponly=False,
        samesite=settings.cookie_samesite,
    )
