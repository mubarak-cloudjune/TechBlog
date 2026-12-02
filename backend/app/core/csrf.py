"""CSRF protection for cookie-authenticated requests.

Two independent layers, because HttpOnly cookies alone do not stop CSRF:

1. **Origin validation** — a browser always sends `Origin` on cross-site unsafe
   requests. Any `Origin` that is not one of the configured frontend origins is
   rejected, whatever the cookies say.
2. **Double-submit token** — the SPA reads the non-HttpOnly `aether_csrf_token`
   cookie and echoes it in the `X-CSRF-Token` header. An attacker's page can
   cause the cookie to be *sent*, but cannot *read* it (same-origin policy), so
   it cannot forge the matching header.

Only requests that carry an authentication cookie are token-checked; bearer-token
requests are immune to CSRF by construction and stay available to scripts.

This is implemented as raw ASGI middleware so a rejection is always the same JSON
error envelope the rest of the API returns.
"""

from __future__ import annotations

import hmac
import json
import secrets
from typing import Any

from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import Settings, get_settings

UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})


def issue_csrf_token() -> str:
    """Return a fresh unpredictable CSRF token."""
    return secrets.token_urlsafe(32)


class CsrfProtectionMiddleware:
    """Reject unsafe cross-origin / unproven requests on cookie sessions."""

    def __init__(self, app: ASGIApp, settings: Settings | None = None) -> None:
        self.app = app
        self.settings = settings or get_settings()

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] not in UNSAFE_METHODS:
            await self.app(scope, receive, send)
            return

        headers = {
            key.decode("latin-1").lower(): value.decode("latin-1")
            for key, value in scope.get("headers", [])
        }
        cookies = self._parse_cookies(headers.get("cookie", ""))

        origin = headers.get("origin")
        if origin and not self._origin_allowed(origin):
            await self._reject(
                scope, receive, send, code="CSRF_ORIGIN_REJECTED",
                message="Request origin is not allowed.",
            )
            return

        uses_cookie_auth = bool(
            cookies.get(self.settings.access_cookie_name)
            or cookies.get(self.settings.refresh_cookie_name)
        )
        if uses_cookie_auth:
            cookie_token = cookies.get(self.settings.csrf_cookie_name)
            header_token = headers.get(self.settings.csrf_header_name.lower())

            if not cookie_token:
                await self._reject(
                    scope, receive, send, code="CSRF_TOKEN_MISSING",
                    message="Missing CSRF token. Call GET /api/v1/auth/csrf first.",
                )
                return

            if not header_token:
                await self._reject(
                    scope, receive, send, code="CSRF_TOKEN_MISSING",
                    message=f"Missing {self.settings.csrf_header_name} header.",
                )
                return

            if not hmac.compare_digest(cookie_token, header_token):
                await self._reject(
                    scope, receive, send, code="CSRF_TOKEN_INVALID",
                    message="CSRF token does not match.",
                )
                return

        await self.app(scope, receive, send)

    def _origin_allowed(self, origin: str) -> bool:
        return origin.rstrip("/") in self.settings.allowed_origins

    @staticmethod
    def _parse_cookies(cookie_header: str) -> dict[str, str]:
        cookies: dict[str, str] = {}
        for chunk in cookie_header.split(";"):
            name, separator, value = chunk.strip().partition("=")
            if separator:
                cookies[name] = value
        return cookies

    async def _reject(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
        *,
        code: str,
        message: str,
    ) -> None:
        body: dict[str, Any] = {"error": {"code": code, "message": message}, "message": message}
        payload = json.dumps(body, separators=(",", ":")).encode("utf-8")
        await send(
            {
                "type": "http.response.start",
                "status": 403,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(payload)).encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": payload})
