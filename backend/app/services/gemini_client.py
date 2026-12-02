"""Minimal Google Gemini REST client.

The project deliberately avoids a vendor SDK: one JSON POST is easy to audit,
mock in tests and pin to a timeout. The API key stays on the server and is sent
as a header (never a query string) so it cannot leak into access logs.
"""

from __future__ import annotations

from typing import Protocol

import httpx

from app.core.config import Settings, get_settings
from app.core.exceptions import RateLimitError, ServiceUnavailableError, UpstreamAIError


class GeminiClient(Protocol):
    """The seam the tests replace with a deterministic fake."""

    def generate_json(self, *, system_instruction: str, prompt: str) -> str: ...


class HttpGeminiClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def generate_json(self, *, system_instruction: str, prompt: str) -> str:
        settings = self.settings
        if not settings.gemini_enabled:
            raise ServiceUnavailableError(
                "AI metadata generation is not configured on this server.",
                code="AI_NOT_CONFIGURED",
            )

        url = (
            f"{settings.gemini_api_base_url.rstrip('/')}/models/"
            f"{settings.gemini_model}:generateContent"
        )
        body = {
            "systemInstruction": {"parts": [{"text": system_instruction}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.4,
                "maxOutputTokens": settings.gemini_max_output_tokens,
                "responseMimeType": "application/json",
            },
        }

        try:
            response = httpx.post(
                url,
                headers={
                    "x-goog-api-key": settings.gemini_api_key or "",
                    "Content-Type": "application/json",
                },
                json=body,
                timeout=settings.gemini_timeout_seconds,
            )
        except httpx.TimeoutException as exc:
            raise UpstreamAIError(
                "The AI provider did not respond in time.",
                code="AI_TIMEOUT",
            ) from exc
        except httpx.HTTPError as exc:
            raise UpstreamAIError(
                "The AI provider is currently unreachable.",
                code="AI_UNAVAILABLE",
            ) from exc

        if response.status_code == 429:
            retry_after = response.headers.get("retry-after", "30")
            raise RateLimitError(
                "The AI provider quota is exhausted. Try again shortly.",
                code="AI_QUOTA_EXCEEDED",
                headers={"Retry-After": retry_after},
            )
        if response.status_code >= 400:
            # Never echo the provider body: it can contain request identifiers
            # we do not want to surface, and it is not actionable to the author.
            raise UpstreamAIError(
                "The AI provider rejected the request.",
                code="AI_PROVIDER_ERROR",
                details={"providerStatus": response.status_code},
            )

        try:
            data = response.json()
            parts = data["candidates"][0]["content"]["parts"]
            text = "".join(part.get("text", "") for part in parts)
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise UpstreamAIError(
                "The AI provider returned an unexpected response.",
                code="AI_INVALID_RESPONSE",
            ) from exc

        if not text.strip():
            raise UpstreamAIError(
                "The AI provider returned an empty response.",
                code="AI_EMPTY_RESPONSE",
            )
        return text
