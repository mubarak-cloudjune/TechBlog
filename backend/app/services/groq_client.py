"""Small, bounded Groq chat-completions client using its OpenAI-compatible API."""

from __future__ import annotations

import time
from typing import Any, Protocol

import httpx

from app.core.config import Settings, get_settings
from app.core.exceptions import RateLimitError, ServiceUnavailableError, UpstreamAIError


class GroqClient(Protocol):
    def generate_json(self, *, system_instruction: str, prompt: str) -> str: ...

    def generate_text(self, *, system_instruction: str, prompt: str) -> str: ...


class HttpGroqClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def generate_json(self, *, system_instruction: str, prompt: str) -> str:
        return self._generate(system_instruction, prompt, json_mode=True)

    def generate_text(self, *, system_instruction: str, prompt: str) -> str:
        return self._generate(system_instruction, prompt, json_mode=False)

    def _generate(self, system_instruction: str, prompt: str, *, json_mode: bool) -> str:
        settings = self.settings
        if not settings.groq_enabled:
            raise ServiceUnavailableError(
                "AI assistance is not configured on this server.",
                code="AI_NOT_CONFIGURED",
            )
        body: dict[str, Any] = {
            "model": settings.groq_model,
            "messages": [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": prompt},
            ],
            "max_tokens": settings.groq_max_tokens,
            "temperature": settings.groq_temperature,
        }
        if json_mode:
            body["response_format"] = {"type": "json_object"}

        url = f"{settings.groq_api_base_url.rstrip('/')}/chat/completions"
        for attempt in range(2):
            try:
                response = httpx.post(
                    url,
                    headers={
                        "Authorization": f"Bearer {settings.groq_api_key}",
                        "Content-Type": "application/json",
                    },
                    json=body,
                    timeout=settings.groq_timeout_seconds,
                )
            except httpx.TimeoutException as exc:
                if attempt == 0:
                    time.sleep(0.2)
                    continue
                raise UpstreamAIError(
                    "The AI provider did not respond in time.", code="AI_TIMEOUT"
                ) from exc
            except httpx.HTTPError as exc:
                if attempt == 0:
                    time.sleep(0.2)
                    continue
                raise UpstreamAIError(
                    "The AI provider is currently unreachable.", code="AI_UNAVAILABLE"
                ) from exc

            if response.status_code == 429:
                raise RateLimitError(
                    "The AI provider quota is exhausted. Try again shortly.",
                    code="AI_QUOTA_EXCEEDED",
                    headers={"Retry-After": response.headers.get("retry-after", "30")},
                )
            if response.status_code >= 500 and attempt == 0:
                time.sleep(0.2)
                continue
            if response.status_code >= 400:
                raise UpstreamAIError(
                    "The AI provider rejected the request.",
                    code="AI_PROVIDER_ERROR",
                    details={"providerStatus": response.status_code},
                )
            try:
                text = response.json()["choices"][0]["message"]["content"]
            except (ValueError, KeyError, IndexError, TypeError) as exc:
                raise UpstreamAIError(
                    "The AI provider returned an unexpected response.",
                    code="AI_INVALID_RESPONSE",
                ) from exc
            if not isinstance(text, str) or not text.strip():
                raise UpstreamAIError(
                    "The AI provider returned an empty response.",
                    code="AI_EMPTY_RESPONSE",
                )
            return text

        raise UpstreamAIError("The AI provider is currently unavailable.", code="AI_UNAVAILABLE")
