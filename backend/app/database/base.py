"""SQLAlchemy declarative base shared by every model.

Models are registered by importing them in `app/models/__init__.py`; Alembic's
`target_metadata` points here, so new model modules must be imported there to be
picked up by autogeneration.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Base class for all ORM models."""
