"""Pydantic schemas for Problem Bank & Test Cases with strict hidden-test isolation."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.config import SUPPORTED_LANGUAGES
from app.models.problem import ComparisonMode, ProblemDifficulty, ProblemStatus


class StarterCodePayload(BaseModel):
    language: str = Field(min_length=1, max_length=32)
    code: str = ""

    @field_validator("language")
    @classmethod
    def _validate_lang(cls, value: str) -> str:
        lang = value.strip().lower()
        if lang not in SUPPORTED_LANGUAGES:
            raise ValueError(f"Unsupported language: {value}")
        return lang


class StarterCodeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    language: str
    code: str


class TestCaseCreate(BaseModel):
    is_public: bool = False
    input_data: str = ""
    expected_output: str = ""
    weight: float = Field(default=1.0, gt=0.0, le=1000.0)
    order_index: int | None = Field(default=None, ge=0)


class TestCaseUpdate(BaseModel):
    is_public: bool | None = None
    input_data: str | None = None
    expected_output: str | None = None
    weight: float | None = Field(default=None, gt=0.0, le=1000.0)
    order_index: int | None = Field(default=None, ge=0)


class TestCaseStaffRead(BaseModel):
    """Full test case schema visible ONLY to Teachers/Judges and Admins."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    problem_id: str
    is_public: bool
    input_data: str
    expected_output: str
    weight: float
    order_index: int
    created_at: datetime


class TestCasePublicRead(BaseModel):
    """Student-safe schema used strictly for public examples (is_public=True)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    input_data: str
    expected_output: str
    order_index: int


class ProblemCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    statement_md: str = ""
    input_format: str = ""
    output_format: str = ""
    constraints: str = ""
    difficulty: ProblemDifficulty = ProblemDifficulty.MEDIUM
    tags: list[str] = Field(default_factory=list)
    time_limit_ms: int = Field(default=2000, ge=100, le=60000)
    memory_limit_kb: int = Field(default=262144, ge=16384, le=2097152)
    max_marks: float = Field(default=100.0, gt=0.0, le=10000.0)
    comparison_mode: ComparisonMode = ComparisonMode.IGNORE_TRAILING_WHITESPACE
    float_epsilon: float = Field(default=1e-6, gt=0.0, le=1.0)
    stop_on_first_fail: bool = False
    count_public_in_score: bool = False
    ai_weight_pct: int = Field(default=20, ge=0, le=100)
    marking_notes: str = ""
    reference_solution_code: str = ""
    reference_solution_lang: str = "python"
    starter_codes: list[StarterCodePayload] = Field(default_factory=list)

    @field_validator("reference_solution_lang")
    @classmethod
    def _validate_ref_lang(cls, value: str) -> str:
        lang = value.strip().lower()
        if lang not in SUPPORTED_LANGUAGES:
            raise ValueError(f"Unsupported reference solution language: {value}")
        return lang

    @field_validator("tags")
    @classmethod
    def _clean_tags(cls, value: list[str]) -> list[str]:
        return list(dict.fromkeys(tag.strip().lower() for tag in value if tag.strip()))[:15]


class ProblemUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=200)
    statement_md: str | None = None
    input_format: str | None = None
    output_format: str | None = None
    constraints: str | None = None
    difficulty: ProblemDifficulty | None = None
    tags: list[str] | None = None
    time_limit_ms: int | None = Field(default=None, ge=100, le=60000)
    memory_limit_kb: int | None = Field(default=None, ge=16384, le=2097152)
    max_marks: float | None = Field(default=None, gt=0.0, le=10000.0)
    comparison_mode: ComparisonMode | None = None
    float_epsilon: float | None = Field(default=None, gt=0.0, le=1.0)
    stop_on_first_fail: bool | None = None
    count_public_in_score: bool | None = None
    ai_weight_pct: int | None = Field(default=None, ge=0, le=100)
    marking_notes: str | None = None
    reference_solution_code: str | None = None
    reference_solution_lang: str | None = None
    starter_codes: list[StarterCodePayload] | None = None

    @field_validator("reference_solution_lang")
    @classmethod
    def _validate_ref_lang(cls, value: str | None) -> str | None:
        if value is None:
            return None
        lang = value.strip().lower()
        if lang not in SUPPORTED_LANGUAGES:
            raise ValueError(f"Unsupported reference solution language: {value}")
        return lang

    @field_validator("tags")
    @classmethod
    def _clean_tags(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return list(dict.fromkeys(tag.strip().lower() for tag in value if tag.strip()))[:15]


class ProblemStaffSummary(BaseModel):
    """List item returned to Teachers/Admins."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    slug: str
    difficulty: ProblemDifficulty
    tags: list[str]
    time_limit_ms: int
    memory_limit_kb: int
    max_marks: float
    status: ProblemStatus
    reference_verified: bool
    public_test_count: int
    hidden_test_count: int
    updated_at: datetime


class ProblemStaffRead(BaseModel):
    """Full problem view returned ONLY to Teachers/Admins."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    slug: str
    statement_md: str
    input_format: str
    output_format: str
    constraints: str
    difficulty: ProblemDifficulty
    tags: list[str]
    time_limit_ms: int
    memory_limit_kb: int
    max_marks: float
    comparison_mode: ComparisonMode
    float_epsilon: float
    stop_on_first_fail: bool
    count_public_in_score: bool
    ai_weight_pct: int
    marking_notes: str
    reference_solution_code: str
    reference_solution_lang: str
    reference_verified: bool
    status: ProblemStatus
    author_id: str | None
    created_at: datetime
    updated_at: datetime
    starter_codes: list[StarterCodeRead]
    test_cases: list[TestCaseStaffRead]


class ProblemStudentSummary(BaseModel):
    """Student-safe published problem list item (zero hidden test metadata)."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    slug: str
    difficulty: ProblemDifficulty
    tags: list[str]
    time_limit_ms: int
    memory_limit_kb: int
    max_marks: float


class ProblemStudentRead(BaseModel):
    """Student-safe published problem view.

    Physically omits marking_notes, reference solution, and ALL hidden test cases.
    """

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    slug: str
    statement_md: str
    input_format: str
    output_format: str
    constraints: str
    difficulty: ProblemDifficulty
    tags: list[str]
    time_limit_ms: int
    memory_limit_kb: int
    max_marks: float
    comparison_mode: ComparisonMode
    starter_codes: list[StarterCodeRead]
    public_test_cases: list[TestCasePublicRead]


class BulkUploadError(BaseModel):
    item: str
    reason: str


class BulkUploadResult(BaseModel):
    created_count: int
    skipped_count: int
    errors: list[BulkUploadError]
