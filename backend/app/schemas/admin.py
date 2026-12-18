"""Admin user management, CSV import, platform settings, audit, and system status schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.config import SUPPORTED_LANGUAGES
from app.models.user import UserRole


class AdminCreateUserRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=150)
    role: UserRole
    password: str | None = Field(default=None, min_length=8, max_length=128)
    is_verified: bool = True
    send_invite_email: bool = True


class AdminUpdateUserRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    role: UserRole | None = None
    is_active: bool | None = None
    is_verified: bool | None = None


class CSVImportError(BaseModel):
    line: int
    email: str | None = None
    reason: str


class CSVImportResult(BaseModel):
    created_count: int
    skipped_count: int
    errors: list[CSVImportError]


class PlatformSettingsRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    enabled_languages: list[str]
    max_time_ms: int
    max_memory_kb: int
    ai_enabled: bool
    smtp_from: str | None
    smtp_enabled: bool
    updated_at: datetime


class PlatformSettingsUpdate(BaseModel):
    enabled_languages: list[str] = Field(min_length=1)
    max_time_ms: int = Field(ge=500, le=60000)
    max_memory_kb: int = Field(ge=16384, le=2097152)
    ai_enabled: bool
    smtp_from: str | None = Field(default=None, max_length=255)
    smtp_enabled: bool

    @field_validator("enabled_languages")
    @classmethod
    def _validate_languages(cls, langs: list[str]) -> list[str]:
        normalized = list(dict.fromkeys(lang.strip().lower() for lang in langs if lang.strip()))
        invalid = [lang for lang in normalized if lang not in SUPPORTED_LANGUAGES]
        if invalid:
            raise ValueError(f"Unsupported languages: {', '.join(invalid)}")
        if not normalized:
            raise ValueError("At least one programming language must be enabled.")
        return normalized


class AuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    actor_id: str | None
    action: str
    target_type: str | None
    target_id: str | None
    metadata_json: dict[str, object] | None
    ip_address: str | None
    created_at: datetime


class ComponentHealth(BaseModel):
    status: str
    detail: str | None = None


class SystemStatusResponse(BaseModel):
    components: dict[str, ComponentHealth]
    user_counts: dict[str, int]
    submission_counts: dict[str, int]
    email_counts: dict[str, int]

