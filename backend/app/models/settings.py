"""Platform-wide administrator settings model."""

from datetime import datetime

from sqlalchemy import Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, DateTimeUTC, JSONType, utc_now


def default_languages() -> list[str]:
    return ["python", "cpp", "java", "javascript"]


class PlatformSettings(Base):
    """Singleton settings row managed by Admin."""

    __tablename__ = "platform_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    enabled_languages: Mapped[list[str]] = mapped_column(
        JSONType, default=default_languages, nullable=False
    )
    max_time_ms: Mapped[int] = mapped_column(Integer, default=10000, nullable=False)
    max_memory_kb: Mapped[int] = mapped_column(Integer, default=524288, nullable=False)
    ai_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    smtp_from: Mapped[str | None] = mapped_column(String(255), nullable=True)
    smtp_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTimeUTC, default=utc_now, onupdate=utc_now, nullable=False
    )

