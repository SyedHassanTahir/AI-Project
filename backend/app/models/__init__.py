"""ORM models exported for Alembic metadata discovery."""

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
    "AuditLog",
    "AuthToken",
    "AuthTokenType",
    "ComparisonMode",
    "EmailLog",
    "EmailStatus",
    "PlatformSettings",
    "Problem",
    "ProblemDifficulty",
    "ProblemStarterCode",
    "ProblemStatus",
    "TestCase",
    "User",
    "UserRole",
    "UserSession",
]

