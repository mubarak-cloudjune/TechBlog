"""Safe AI readiness metadata and an optional SDK seam.

The metadata assistant itself lives in `ai_metadata_service.py` and talks to the
Gemini REST endpoint over `httpx`, which keeps it easy to audit and mock. This
module only reports whether a server-side key exists so operators can probe
readiness without exposing the key. Recommendations are deterministic and do
not use embeddings.
"""

from __future__ import annotations

from typing import Any

from app.core.config import get_settings


class AIService:
    """Backend-only wrapper around the Google Gemini API."""

    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def is_configured(self) -> bool:
        """True when a non-empty Gemini API key is configured on the server."""
        return bool(self.settings.gemini_api_key and self.settings.gemini_api_key.strip())

    def status(self) -> dict[str, Any]:
        """Return safe AI readiness metadata (never exposes the API key)."""
        return {
            "configured": self.is_configured,
            "model": self.settings.gemini_model,
            "features": ["metadata"],
        }

    def _client(self) -> Any:
        """Lazily construct a `google.genai.Client` when AI features are invoked."""
        if not self.is_configured:
            raise RuntimeError("GEMINI_API_KEY is not configured on the server.")
        from google import genai  # type: ignore[import-not-found]

        return genai.Client(api_key=self.settings.gemini_api_key)
