"""Shared Pydantic building blocks.

The API speaks camelCase to clients (`emailVerified`, `joinedAt`, ...) because
that is the contract the React app was written against, while Python stays
snake_case internally. `CamelModel` bridges the two once, for every schema.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


def to_camel(value: str) -> str:
    head, *tail = value.split("_")
    return head + "".join(part.capitalize() for part in tail)


class CamelModel(BaseModel):
    """Base for response models that must serialize as camelCase."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )
