"""Health and readiness checks."""

from __future__ import annotations

import logging

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

logger = logging.getLogger("techblog.health")


class HealthService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def database_is_reachable(self) -> bool:
        """Execute a trivial statement; never surface the error to the caller."""
        try:
            self.db.execute(text("SELECT 1"))
            return True
        except SQLAlchemyError:
            logger.warning("Database readiness probe failed", exc_info=True)
            return False
