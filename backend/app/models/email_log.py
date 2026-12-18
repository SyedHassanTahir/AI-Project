"""Email delivery log model."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import Enum, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, DateTimeUTC, utc_now, uuid_str


class EmailStatus(StrEnum):
    """Delivery status for outgoing platform emails."""

    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"


class EmailLog(Base):
    """Tracks every outgoing email attempt and outcome."""

    __tablename__ = "email_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    recipient: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    email_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[EmailStatus] = mapped_column(
        Enum(EmailStatus, values_callable=lambda e: [m.value for m in e], name="email_status_enum"),
        default=EmailStatus.PENDING,
        nullable=False,
        index=True,
    )
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTimeUTC, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTimeUTC, default=utc_now, nullable=False)

