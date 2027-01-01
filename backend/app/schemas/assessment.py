"""Pydantic schemas for Tests, Drafts, Submissions, AI Judge, Standings, and Integrity Events."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.assessment import AggregationMode, IntegrityEventType, ScoringMode


class TestCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = ""
    opens_at: datetime
    closes_at: datetime
    duration_minutes: int = Field(default=60, ge=5, le=1440)
    allowed_languages: list[str] = Field(
        default_factory=lambda: ["python", "cpp", "java", "javascript"]
    )
    max_submissions_per_problem: int = Field(default=10, ge=1, le=200)
    scoring_mode: ScoringMode = ScoringMode.PARTIAL
    aggregation_mode: AggregationMode = AggregationMode.BEST
    wrong_attempt_penalty: float = Field(default=0.0, ge=0.0, le=100.0)
    access_code: str | None = Field(default=None, max_length=64)
    access_password: str | None = Field(default=None, max_length=128)
    show_standings: bool = False
    show_ai_feedback: bool = False


class TestUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    description: str | None = None
    opens_at: datetime | None = None
    closes_at: datetime | None = None
    duration_minutes: int | None = Field(default=None, ge=5, le=1440)
    allowed_languages: list[str] | None = None
    max_submissions_per_problem: int | None = Field(default=None, ge=1, le=200)
    scoring_mode: ScoringMode | None = None
    aggregation_mode: AggregationMode | None = None
    wrong_attempt_penalty: float | None = Field(default=None, ge=0.0, le=100.0)
    access_code: str | None = None
    show_standings: bool | None = None
    show_ai_feedback: bool | None = None
    results_released: bool | None = None


class TestProblemAttach(BaseModel):
    problem_id: str
    order_index: int = Field(default=0, ge=0)
    marks_override: float | None = Field(default=None, gt=0.0)


class TestAssignStudents(BaseModel):
    student_emails: list[str] = Field(min_length=1)


class TestReleaseUpdate(BaseModel):
    results_released: bool
    show_standings: bool | None = None
    show_ai_feedback: bool | None = None


class JoinTestRequest(BaseModel):
    access_code: str | None = None
    access_password: str | None = None


class DraftSaveRequest(BaseModel):
    language: str = Field(min_length=1, max_length=32)
    code: str


class RunCodeRequest(BaseModel):
    language: str = Field(min_length=1, max_length=32)
    code: str
    custom_input: str | None = None


class SubmitCodeRequest(BaseModel):
    language: str = Field(min_length=1, max_length=32)
    code: str


class OverrideSubmissionRequest(BaseModel):
    override_score: float | None = Field(default=None, ge=0.0, le=10000.0)
    teacher_feedback: str = ""
    flagged_for_review: bool | None = None


class IntegrityEventCreate(BaseModel):
    event_type: IntegrityEventType
    metadata: dict[str, object] | None = None


class TestSummaryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    description: str
    opens_at: datetime
    closes_at: datetime
    duration_minutes: int
    allowed_languages: list[str]
    max_submissions_per_problem: int
    scoring_mode: ScoringMode
    aggregation_mode: AggregationMode
    wrong_attempt_penalty: float
    access_code: str | None
    results_released: bool
    show_standings: bool
    show_ai_feedback: bool
    created_at: datetime


class AIJudgeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: str
    assessment: str | None
    score: float | None
    reasoning: str | None
    detected_issues_json: list[str]
    estimated_time_complexity: str | None
    estimated_space_complexity: str | None
    code_quality_notes: str | None
    confidence: float | None
    hardcoding_or_cheating_suspected: bool
    model_name: str
    prompt_version: str
    created_at: datetime
