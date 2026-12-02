"""Dialect-aware column types.

PostgreSQL is the production database and the only place JSONB and full-text
search exist. The test suite runs on SQLite (no external service needed), so the
types degrade to portable equivalents there while production keeps the real thing.
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR

#: JSONB on PostgreSQL, generic JSON on SQLite.
JsonType = sa.JSON().with_variant(JSONB(), "postgresql")

#: `tsvector` on PostgreSQL; a plain TEXT column on SQLite, where the search
#: repository falls back to `ILIKE`.
SearchVectorType = sa.Text().with_variant(TSVECTOR(), "postgresql")
