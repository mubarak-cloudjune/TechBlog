"""Prompt templates for the Gemini metadata assistant.

Keeping prompts in one module makes them reviewable and keeps provider-specific
wording out of the HTTP layer. The model is asked for a strict JSON object; the
service validates the shape and rejects anything unusable instead of guessing.
"""

from __future__ import annotations

from app.schemas.ai import AiMetadataRequest

SYSTEM_INSTRUCTION = """\
You are the metadata editor for TechBlog, a technical publication about AI,
software engineering and adjacent disciplines.

Return ONE JSON object and nothing else. Do not wrap it in markdown fences and
do not add commentary. The object must have exactly these keys:

{
  "title": "string, 2-250 characters, specific and compelling",
  "subtitle": "string, 0-300 characters",
  "excerpt": "string, 0-600 characters, a self-contained summary",
  "seoDescription": "string, 80-160 characters, plain text",
  "tags": ["up to 8 short tag names"],
  "category": "one category slug from the allowed list, or null",
  "readingLevel": "beginner | intermediate | advanced",
  "readingTimeMinutes": integer between 1 and 180
}

Rules:
- Never invent facts that are not supported by the draft.
- Prefer concrete, technical language over marketing language.
- Tags must be short (1-4 words) and reuse the existing tag list when sensible.
- `category` MUST be one of the allowed category slugs (or null if none fits).
- Estimate reading time from the draft at roughly 220 words per minute.
"""


def build_metadata_prompt(
    payload: AiMetadataRequest,
    *,
    allowed_categories: list[tuple[str, str]],
    existing_tags: list[str],
) -> str:
    category_lines = "\n".join(
        f"- {slug} ({name})" for slug, name in allowed_categories
    ) or "- (no categories configured)"
    tag_line = ", ".join(existing_tags[:200]) or "(none configured)"

    working_title = payload.title or "(none supplied)"
    working_category = payload.category or "(none supplied)"
    working_tags = ", ".join(payload.tags) or "(none)"

    return f"""\
Allowed category slugs:
{category_lines}

Existing tag vocabulary (reuse when appropriate):
{tag_line}

Working title: {working_title}
Working category: {working_category}
Working tags: {working_tags}

Draft:
---
{payload.content}
---

Produce the JSON metadata object now.
"""
