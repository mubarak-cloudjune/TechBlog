"""Presentation-only taxonomy helpers.

`tone` and `coverIllustration` are UI concepts: the frontend picks a pastel
palette and an illustration from a small closed set. They are *derived* here
instead of being stored, so the database keeps exactly the schema the project
specification defines and no client-supplied value can break the palette.

The ten canonical disciplines map to the same tones the frontend's mock data
uses, so a migrated catalogue looks identical to the demo one.
"""

from __future__ import annotations

import re
import unicodedata

PASTEL_TONES: tuple[str, ...] = ("blue", "lavender", "sage", "amber", "peach", "rose")

CATEGORY_TONES: dict[str, str] = {
    "artificial-intelligence": "blue",
    "generative-ai": "lavender",
    "machine-learning": "amber",
    "web-development": "sage",
    "software-engineering": "sage",
    "python": "amber",
    "cloud-computing": "peach",
    "devops": "blue",
    "cybersecurity": "rose",
    "emerging-tech": "lavender",
}

COVER_ILLUSTRATIONS: tuple[str, ...] = (
    "neural",
    "distributed",
    "python",
    "cloud",
    "security",
    "web",
)

CATEGORY_COVERS: dict[str, str] = {
    "artificial-intelligence": "neural",
    "generative-ai": "neural",
    "machine-learning": "neural",
    "web-development": "web",
    "software-engineering": "distributed",
    "python": "python",
    "cloud-computing": "cloud",
    "devops": "cloud",
    "cybersecurity": "security",
    "emerging-tech": "web",
}

_UNCATEGORIZED = "uncategorized"


def _stable_index(value: str, modulo: int) -> int:
    """Deterministic, process-independent bucket for `value`."""
    total = 0
    for index, character in enumerate(value or _UNCATEGORIZED):
        total = (total * 31 + ord(character) + index) % 1_000_003
    return total % modulo


def category_tone(slug: str) -> str:
    return CATEGORY_TONES.get(slug) or PASTEL_TONES[_stable_index(slug, len(PASTEL_TONES))]


def author_tone(slug: str) -> str:
    return PASTEL_TONES[_stable_index(f"author:{slug}", len(PASTEL_TONES))]


def cover_illustration(article_slug: str, category_slug: str | None, explicit: str | None) -> str:
    """Prefer the stored value, then the category default, then a stable fallback."""
    if explicit:
        return explicit
    if category_slug and category_slug in CATEGORY_COVERS:
        return CATEGORY_COVERS[category_slug]
    return COVER_ILLUSTRATIONS[_stable_index(article_slug, len(COVER_ILLUSTRATIONS))]


def slugify(value: str, *, max_length: int = 200) -> str:
    """Lowercase ASCII slug with single hyphens (no third-party dependency)."""
    normalized = unicodedata.normalize("NFKD", value or "")
    ascii_only = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_only).strip("-")
    return slug[:max_length].strip("-")


def short_name(name: str) -> str:
    """`Artificial Intelligence` -> `AI`; kept short for category chips."""
    words = [word for word in name.split() if word]
    acronym = "".join(word[0].upper() for word in words)
    return (acronym if len(acronym) >= 2 else name[:12]).strip()
