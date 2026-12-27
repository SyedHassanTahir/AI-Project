"""Problem, StarterCode, and TestCase ORM models."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, DateTimeUTC, JSONType, utc_now, uuid_str


class ProblemDifficulty(StrEnum):
    """Problem difficulty levels."""

    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class ProblemStatus(StrEnum):
    """Lifecycle status of a coding problem."""

    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class ComparisonMode(StrEnum):
    """Output comparison modes (FR-PROB-05)."""

    EXACT = "exact"
    IGNORE_TRAILING_WHITESPACE = "ignore_trailing_whitespace"
    TOKEN = "token"
    FLOAT_TOLERANCE = "float_tolerance"


class Problem(Base):
    """Reusable coding problem belonging to the question bank."""

    __tablename__ = "problems"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(220), unique=True, index=True, nullable=False)
    statement_md: Mapped[str] = mapped_column(Text, nullable=False, default="")
    input_format: Mapped[str] = mapped_column(Text, nullable=False, default="")
    output_format: Mapped[str] = mapped_column(Text, nullable=False, default="")
    constraints: Mapped[str] = mapped_column(Text, nullable=False, default="")
    difficulty: Mapped[ProblemDifficulty] = mapped_column(
        Enum(
            ProblemDifficulty,
            values_callable=lambda e: [m.value for m in e],
            name="problem_difficulty_enum",
        ),
        nullable=False,
        default=ProblemDifficulty.MEDIUM,
        index=True,
    )
    tags: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    time_limit_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=2000)
    memory_limit_kb: Mapped[int] = mapped_column(Integer, nullable=False, default=262144)
    max_marks: Mapped[float] = mapped_column(Float, nullable=False, default=100.0)
    comparison_mode: Mapped[ComparisonMode] = mapped_column(
        Enum(
            ComparisonMode,
            values_callable=lambda e: [m.value for m in e],
            name="comparison_mode_enum",
        ),
        nullable=False,
        default=ComparisonMode.IGNORE_TRAILING_WHITESPACE,
    )
    float_epsilon: Mapped[float] = mapped_column(Float, nullable=False, default=1e-6)
    stop_on_first_fail: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    count_public_in_score: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ai_weight_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    marking_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    reference_solution_code: Mapped[str] = mapped_column(Text, nullable=False, default="")
    reference_solution_lang: Mapped[str] = mapped_column(
        String(32), nullable=False, default="python"
    )
    reference_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[ProblemStatus] = mapped_column(
        Enum(
            ProblemStatus,
            values_callable=lambda e: [m.value for m in e],
            name="problem_status_enum",
        ),
        nullable=False,
        default=ProblemStatus.DRAFT,
        index=True,
    )
    author_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTimeUTC, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTimeUTC, default=utc_now, onupdate=utc_now, nullable=False
    )

    starter_codes: Mapped[list["ProblemStarterCode"]] = relationship(
        back_populates="problem", cascade="all, delete-orphan"
    )
    test_cases: Mapped[list["TestCase"]] = relationship(
        back_populates="problem",
        cascade="all, delete-orphan",
        order_by="TestCase.order_index",
    )


class ProblemStarterCode(Base):
    """Per-language starter template loaded into the student solve editor."""

    __tablename__ = "problem_starter_codes"
    __table_args__ = (UniqueConstraint("problem_id", "language", name="uq_starter_problem_lang"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    problem_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("problems.id", ondelete="CASCADE"), nullable=False, index=True
    )
    language: Mapped[str] = mapped_column(String(32), nullable=False)
    code: Mapped[str] = mapped_column(Text, nullable=False, default="")

    problem: Mapped[Problem] = relationship(back_populates="starter_codes")


class TestCase(Base):
    """Public or strictly server-only hidden test case for a problem."""

    __tablename__ = "test_cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    problem_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("problems.id", ondelete="CASCADE"), nullable=False, index=True
    )
    is_public: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    input_data: Mapped[str] = mapped_column(Text, nullable=False, default="")
    expected_output: Mapped[str] = mapped_column(Text, nullable=False, default="")
    weight: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTimeUTC, default=utc_now, nullable=False)

    problem: Mapped[Problem] = relationship(back_populates="test_cases")
