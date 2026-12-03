"""Safe readiness metadata for Groq text generation and local embeddings."""

from __future__ import annotations

from typing import Any

from app.core.config import get_settings


class AIService:
    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def is_configured(self) -> bool:
        return self.settings.groq_enabled

    def status(self) -> dict[str, Any]:
        """Return model names and readiness without exposing credentials."""
        return {
            "configured": self.is_configured,
            "provider": "groq",
            "model": self.settings.groq_model,
            "features": ["metadata", "article-chat", "summarize", "explain"],
            "embeddings": {
                "provider": self.settings.embedding_provider,
                "model": self.settings.embedding_model,
                "dimension": self.settings.embedding_dimension,
                "enabled": self.settings.embedding_enabled,
            },
        }
