"""Models for timed tests, enrollments, drafts, submissions, AI Judge, and integrity events."""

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


class ScoringMode(StrEnum):
    """Per-test scoring mode (FR-SCORE-01)."""

    PARTIAL = "partial"
    ALL_OR_NOTHING = "all_or_nothing"


class AggregationMode(StrEnum):
    """Which submission counts toward the student's problem score (FR-SCORE-02)."""

    BEST = "best"
    LAST = "last"


class SubmissionStatus(StrEnum):
    """Lifecycle state of a student submission (FR-SOLVE-05)."""

    QUEUED = "queued"
    RUNNING = "running"
    FINISHED = "finished"


class AIStatus(StrEnum):
    """Outcome state of the AI Judge background evaluation."""

    PENDING = "pending"
    COMPLETED = "completed"
    UNAVAILABLE = "unavailable"
    DISABLED = "disabled"


class AIAssessmentLabel(StrEnum):
    """Structured AI Judge assessment labels (FR-AI-02)."""

    LIKELY_CORRECT = "likely_correct"
    PARTIALLY_CORRECT = "partially_correct"
    LIKELY_INCORRECT = "likely_incorrect"


class IntegrityEventType(StrEnum):
    """Client integrity events recorded during a test (FR-INT-01)."""

    TAB_SWITCH = "tab_switch"
    FOCUS_LOSS = "focus_loss"
    PASTE = "paste"
    FULLSCREEN_EXIT = "fullscreen_exit"


def _default_langs() -> list[str]:
    return ["python", "cpp", "java", "javascript"]


class Test(Base):
    """Timed coding assessment composed from the reusable problem bank."""

    __tablename__ = "tests"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    opens_at: Mapped[datetime] = mapped_column(DateTimeUTC, nullable=False)
    closes_at: Mapped[datetime] = mapped_column(DateTimeUTC, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    allowed_languages: Mapped[list[str]] = mapped_column(
        JSONType, nullable=False, default=_default_langs
    )
    max_submissions_per_problem: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    scoring_mode: Mapped[ScoringMode] = mapped_column(
        Enum(ScoringMode, values_callable=lambda e: [m.value for m in e], name="scoring_mode_enum"),
        nullable=False,
        default=ScoringMode.PARTIAL,
    )
    aggregation_mode: Mapped[AggregationMode] = mapped_column(
        Enum(
            AggregationMode,
            values_callable=lambda e: [m.value for m in e],
            name="aggregation_mode_enum",
        ),
        nullable=False,
        default=AggregationMode.BEST,
    )
    wrong_attempt_penalty: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    access_code: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    access_password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    results_released: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    show_standings: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    show_ai_feedback: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_by: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTimeUTC, default=utc_now, nullable=False)

    problems: Mapped[list["TestProblem"]] = relationship(
        back_populates="test", cascade="all, delete-orphan", order_by="TestProblem.order_index"
    )
    enrollments: Mapped[list["TestEnrollment"]] = relationship(
        back_populates="test", cascade="all, delete-orphan"
    )


class TestProblem(Base):
    """Link table assigning a problem to a timed test."""

    __tablename__ = "test_problems"
    __table_args__ = (UniqueConstraint("test_id", "problem_id", name="uq_test_problem"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    test_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    problem_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("problems.id", ondelete="CASCADE"), nullable=False, index=True
    )
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    marks_override: Mapped[float | None] = mapped_column(Float, nullable=True)

    test: Mapped[Test] = relationship(back_populates="problems")


class TestEnrollment(Base):
    """Student assignment and active session deadline for a test."""

    __tablename__ = "test_enrollments"
    __table_args__ = (UniqueConstraint("test_id", "student_id", name="uq_test_enrollment"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    test_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTimeUTC, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTimeUTC, nullable=True)
    auto_submitted_at: Mapped[datetime | None] = mapped_column(DateTimeUTC, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTimeUTC, default=utc_now, nullable=False)

    test: Mapped[Test] = relationship(back_populates="enrollments")


class Draft(Base):
    """Autosaved editor code per (student, test, problem, language)."""

    __tablename__ = "drafts"
    __table_args__ = (
        UniqueConstraint(
            "student_id", "test_id", "problem_id", "language", name="uq_draft_key"
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    test_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    problem_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("problems.id", ondelete="CASCADE"), nullable=False, index=True
    )
    language: Mapped[str] = mapped_column(String(32), nullable=False)
    code: Mapped[str] = mapped_column(Text, nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTimeUTC, default=utc_now, onupdate=utc_now, nullable=False
    )


class Submission(Base):
    """Official judged student submission."""

    __tablename__ = "submissions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    test_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    problem_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("problems.id", ondelete="CASCADE"), nullable=False, index=True
    )
    language: Mapped[str] = mapped_column(String(32), nullable=False)
    code: Mapped[str] = mapped_column(Text, nullable=False)
    is_auto_submitted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[SubmissionStatus] = mapped_column(
        Enum(
            SubmissionStatus,
            values_callable=lambda e: [m.value for m in e],
            name="submission_status_enum",
        ),
        nullable=False,
        default=SubmissionStatus.QUEUED,
        index=True,
    )
    overall_verdict: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    passed_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    execution_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    ai_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    final_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    override_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    teacher_feedback: Mapped[str] = mapped_column(Text, nullable=False, default="")
    flagged_for_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    flag_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    execution_time_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    memory_kb: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTimeUTC, default=utc_now, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTimeUTC, nullable=True)

    test_results: Mapped[list["SubmissionTestResult"]] = relationship(
        back_populates="submission",
        cascade="all, delete-orphan",
        order_by="SubmissionTestResult.order_index",
    )
    ai_assessment: Mapped["AIJudgeAssessment | None"] = relationship(
        back_populates="submission", uselist=False, cascade="all, delete-orphan"
    )


class SubmissionTestResult(Base):
    """Per-test-case execution result stored for staff; stripped strictly for students."""

    __tablename__ = "submission_test_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    submission_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("submissions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    test_case_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("test_cases.id", ondelete="CASCADE"), nullable=False
    )
    order_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_public: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    verdict: Mapped[str] = mapped_column(String(64), nullable=False)
    time_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    memory_kb: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    actual_output_snippet: Mapped[str | None] = mapped_column(Text, nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    submission: Mapped[Submission] = relationship(back_populates="test_results")


class AIJudgeAssessment(Base):
    """Structured AI Judge assessment and audit trail (FR-AI-02, FR-AI-09)."""

    __tablename__ = "ai_judge_assessments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    submission_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("submissions.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    status: Mapped[AIStatus] = mapped_column(
        Enum(AIStatus, values_callable=lambda e: [m.value for m in e], name="ai_status_enum"),
        nullable=False,
        default=AIStatus.PENDING,
    )
    assessment: Mapped[str | None] = mapped_column(String(64), nullable=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    reasoning: Mapped[str | None] = mapped_column(Text, nullable=True)
    detected_issues_json: Mapped[list[str]] = mapped_column(JSONType, nullable=False, default=list)
    estimated_time_complexity: Mapped[str | None] = mapped_column(String(64), nullable=True)
    estimated_space_complexity: Mapped[str | None] = mapped_column(String(64), nullable=True)
    code_quality_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    hardcoding_or_cheating_suspected: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    model_name: Mapped[str] = mapped_column(String(100), nullable=False, default="mock-judge-v1")
    prompt_version: Mapped[str] = mapped_column(String(64), nullable=False, default="ai_judge_v1.0")
    raw_response: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTimeUTC, default=utc_now, nullable=False)

    submission: Mapped[Submission] = relationship(back_populates="ai_assessment")


class IntegrityEvent(Base):
    """Academic integrity monitoring events during a timed test (FR-INT-01)."""

    __tablename__ = "integrity_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    student_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    test_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    problem_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("problems.id", ondelete="SET NULL"), nullable=True
    )
    event_type: Mapped[IntegrityEventType] = mapped_column(
        Enum(
            IntegrityEventType,
            values_callable=lambda e: [m.value for m in e],
            name="integrity_event_type_enum",
        ),
        nullable=False,
    )
    metadata_json: Mapped[dict[str, object] | None] = mapped_column(JSONType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTimeUTC, default=utc_now, nullable=False)
