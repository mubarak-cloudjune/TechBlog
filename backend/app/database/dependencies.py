"""FastAPI dependency that provides a request-scoped database session."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.database.connection import SessionLocal


def get_db() -> Iterator[Session]:
    """Yield a session and guarantee it is closed (and rolled back on failure)."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        # Leaving a failed transaction open would poison the pooled connection.
        db.rollback()
        raise
    finally:
        db.close()


SessionDep = Annotated[Session, Depends(get_db)]
