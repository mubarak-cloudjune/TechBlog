"""Groq-backed metadata suggestions.

Responsibilities kept here (and out of the router):

* enforce the input size ceiling and reject unusable drafts;
* build a prompt from the *existing* category and tag vocabulary;
* call the injected provider client with a strict timeout;
* parse and validate the JSON, mapping suggestions back onto existing rows;
* never persist anything and never publish anything.

The service accepts a `GroqClient` seam, so tests use a deterministic fake and
never make a live API call.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.exceptions import UpstreamAIError, ValidationAppError
from app.core.taxonomy import slugify
from app.repositories.category_repository import CategoryRepository
from app.repositories.tag_repository import TagRepository
from app.schemas.ai import AiMetadataRequest, AiMetadataResponse, ReadingLevel
from app.services.ai_prompts import SYSTEM_INSTRUCTION, build_metadata_prompt
from app.services.groq_client import GroqClient, HttpGroqClient

logger = logging.getLogger("techblog.ai")

_VALID_LEVELS = {"beginner", "intermediate", "advanced"}
_MAX_TAGS = 8


class _ModelMetadata(BaseModel):
    """Lenient view of the model's JSON; normalisation happens afterwards."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    title: str | None = None
    subtitle: str | None = None
    excerpt: str | None = None
    seo_description: str | None = Field(default=None, alias="seoDescription")
    tags: list[str] | None = None
    category: str | None = None
    reading_level: str | None = Field(default=None, alias="readingLevel")
    reading_time_minutes: int | None = Field(default=None, alias="readingTimeMinutes")


def _strip_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        if text.endswith("```"):
            text = text[:-3]
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return text
    return text[start : end + 1]


def _clean(value: str | None, *, limit: int) -> str:
    return (value or "").strip()[:limit]


def _estimate_reading_time(content: str) -> int:
    words = len(content.split())
    return max(1, min(180, round(words / 220)))


class AiMetadataService:
    def __init__(
        self,
        db: Session,
        *,
        client: GroqClient | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.db = db
        self.settings = settings or get_settings()
        self.client = client or HttpGroqClient(self.settings)
        self.categories = CategoryRepository(db)
        self.tags = TagRepository(db)

    # ------------------------------------------------------------------ public
    def generate(self, payload: AiMetadataRequest) -> AiMetadataResponse:
        if len(payload.content) > self.settings.groq_max_input_chars:
            raise ValidationAppError(
                "The draft is too large for metadata generation.",
                code="AI_INPUT_TOO_LARGE",
                details={
                    "field": "content",
                    "maxCharacters": self.settings.groq_max_input_chars,
                },
            )

        category_rows = self.categories.list_with_counts()
        allowed_categories = [(category.slug, category.name) for category, _ in category_rows]
        tag_rows = self.tags.list_with_counts()
        existing_tags = [tag.name for tag, _ in tag_rows]
        tag_lookup = self._tag_lookup(tag_rows)

        prompt = build_metadata_prompt(
            payload,
            allowed_categories=allowed_categories,
            existing_tags=existing_tags,
        )
        raw = self.client.generate_json(
            system_instruction=SYSTEM_INSTRUCTION,
            prompt=prompt,
        )

        try:
            decoded = json.loads(_strip_fences(raw))
            if not isinstance(decoded, dict):
                raise ValueError("metadata must be a JSON object")
            metadata = _ModelMetadata.model_validate(decoded)
        except (ValueError, TypeError) as exc:
            logger.warning("AI metadata returned invalid JSON: %s", exc)
            raise UpstreamAIError(
                "The AI provider returned malformed metadata.",
                code="AI_INVALID_JSON",
            ) from exc

        return self._normalise(
            metadata,
            payload,
            allowed_categories=allowed_categories,
            tag_lookup=tag_lookup,
        )

    # ----------------------------------------------------------------- helpers
    @staticmethod
    def _tag_lookup(tag_rows: list[Any]) -> dict[str, str]:
        lookup: dict[str, str] = {}
        for tag, _count in tag_rows:
            lookup[tag.slug.lower()] = tag.name
            lookup[tag.name.lower()] = tag.name
            lookup[slugify(tag.name, max_length=150)] = tag.name
        return lookup

    def _normalise(
        self,
        metadata: _ModelMetadata,
        payload: AiMetadataRequest,
        *,
        allowed_categories: list[tuple[str, str]],
        tag_lookup: dict[str, str],
    ) -> AiMetadataResponse:
        title = _clean(metadata.title, limit=250) or _clean(payload.title, limit=250)
        if not title:
            first_line = payload.content.strip().splitlines()[0]
            title = first_line[:250] or "Untitled draft"

        excerpt = _clean(metadata.excerpt, limit=600)
        if not excerpt:
            excerpt = payload.content.strip()[:600]

        seo_description = _clean(metadata.seo_description, limit=160)
        if not seo_description:
            seo_description = excerpt[:160]

        tags: list[str] = []
        for suggestion in metadata.tags or []:
            if not isinstance(suggestion, str):
                continue
            key = suggestion.strip().lower()
            canonical = tag_lookup.get(key) or tag_lookup.get(
                slugify(suggestion, max_length=150)
            )
            if canonical and canonical not in tags:
                tags.append(canonical)
            if len(tags) >= _MAX_TAGS:
                break

        if not tags:
            # Fall back to tags the author already selected, but only when they
            # exist in the vocabulary (the article endpoint enforces this too).
            for suggestion in payload.tags:
                canonical = tag_lookup.get(suggestion.strip().lower()) or tag_lookup.get(
                    slugify(suggestion, max_length=150)
                )
                if canonical and canonical not in tags:
                    tags.append(canonical)
                if len(tags) >= _MAX_TAGS:
                    break

        category = self._resolve_category(
            metadata.category,
            payload.category,
            allowed_categories=allowed_categories,
        )

        level = (metadata.reading_level or "").strip().lower()
        reading_level: ReadingLevel = (
            level if level in _VALID_LEVELS else "intermediate"  # type: ignore[assignment]
        )

        reading_time = metadata.reading_time_minutes
        if not isinstance(reading_time, int) or not 1 <= reading_time <= 180:
            reading_time = _estimate_reading_time(payload.content)

        return AiMetadataResponse(
            title=title,
            subtitle=_clean(metadata.subtitle, limit=300),
            excerpt=excerpt,
            seo_description=seo_description,
            tags=tags,
            category=category,
            reading_level=reading_level,
            reading_time_minutes=reading_time,
            model=self.settings.groq_model,
            provider="groq",
        )

    @staticmethod
    def _resolve_category(
        suggested: str | None,
        requested: str | None,
        *,
        allowed_categories: list[tuple[str, str]],
    ) -> str | None:
        slugs = {slug for slug, _name in allowed_categories}
        names = {name.lower(): slug for slug, name in allowed_categories}

        candidate = (suggested or "").strip()
        if candidate:
            normalised = slugify(candidate, max_length=150)
            if normalised in slugs:
                return normalised
            if candidate.lower() in names:
                return names[candidate.lower()]

        requested_clean = (requested or "").strip()
        if requested_clean and requested_clean in slugs:
            return requested_clean
        return None
