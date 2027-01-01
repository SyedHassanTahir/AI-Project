"""ORM models exported for Alembic metadata discovery."""

from app.models.assessment import (
    AggregationMode,
    AIAssessmentLabel,
    AIJudgeAssessment,
    AIStatus,
    Draft,
    IntegrityEvent,
    IntegrityEventType,
    ScoringMode,
    Submission,
    SubmissionStatus,
    SubmissionTestResult,
    Test,
    TestEnrollment,
    TestProblem,
)
from app.models.audit import AuditLog
from app.models.email_log import EmailLog, EmailStatus
from app.models.problem import (
    ComparisonMode,
    Problem,
    ProblemDifficulty,
    ProblemStarterCode,
    ProblemStatus,
    TestCase,
)
from app.models.settings import PlatformSettings
from app.models.user import AuthToken, AuthTokenType, User, UserRole, UserSession

__all__ = [
    "AIAssessmentLabel",
    "AIJudgeAssessment",
    "AIStatus",
    "AggregationMode",
    "AuditLog",
    "AuthToken",
    "AuthTokenType",
    "ComparisonMode",
    "Draft",
    "EmailLog",
    "EmailStatus",
    "IntegrityEvent",
    "IntegrityEventType",
    "PlatformSettings",
    "Problem",
    "ProblemDifficulty",
    "ProblemStarterCode",
    "ProblemStatus",
    "ScoringMode",
    "Submission",
    "SubmissionStatus",
    "SubmissionTestResult",
    "Test",
    "TestCase",
    "TestEnrollment",
    "TestProblem",
    "User",
    "UserRole",
    "UserSession",
]

