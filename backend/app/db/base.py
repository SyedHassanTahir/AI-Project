"""SQLAlchemy declarative base and shared column type helpers."""

from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import JSON, DateTime
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """Shared declarative base for all ORM models."""


def uuid_str() -> str:
    """Return a new UUID4 string."""
    return str(uuid4())


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(UTC)


JSONType = JSON().with_variant(JSONB, "postgresql")
DateTimeUTC = DateTime(timezone=True)

