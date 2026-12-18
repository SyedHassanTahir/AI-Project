"""Admin user management, bulk CSV student import, platform settings, and system status."""

import csv
import io

import httpx
import redis
from fastapi import HTTPException, status
from pydantic import EmailStr, TypeAdapter, ValidationError
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import generate_token, hash_password
from app.models.audit import AuditLog
from app.models.email_log import EmailLog, EmailStatus
from app.models.settings import PlatformSettings
from app.models.user import User, UserRole
from app.schemas.admin import (
    AdminCreateUserRequest,
    AdminUpdateUserRequest,
    ComponentHealth,
    CSVImportError,
    CSVImportResult,
    PlatformSettingsUpdate,
    SystemStatusResponse,
)
from app.services.audit import record_audit
from app.services.email import EmailService

_email_adapter = TypeAdapter(EmailStr)


def get_or_create_platform_settings(db: Session) -> PlatformSettings:
    """Return singleton PlatformSettings row, creating defaults if missing."""
    settings_row = db.get(PlatformSettings, 1)
    if settings_row is None:
        settings_row = PlatformSettings(id=1)
        db.add(settings_row)
        db.commit()
        db.refresh(settings_row)
    return settings_row


def list_users(
    db: Session,
    *,
    role: UserRole | None = None,
    search: str | None = None,
    is_active: bool | None = None,
) -> list[User]:
    """List users with optional role, active, and search filters."""
    stmt = select(User).order_by(User.created_at.desc())
    if role is not None:
        stmt = stmt.where(User.role == role)
    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)
    if search:
        pattern = f"%{search.strip().lower()}%"
        stmt = stmt.where(
            or_(func.lower(User.email).like(pattern), func.lower(User.full_name).like(pattern))
        )
    return list(db.scalars(stmt).all())


def create_user_by_admin(
    db: Session,
    *,
    payload: AdminCreateUserRequest,
    actor: User,
    ip_address: str | None,
    email_service: EmailService,
) -> User:
    """Create a user account as Admin."""
    normalized_email = payload.email.strip().lower()
    if db.scalar(select(User).where(User.email == normalized_email)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    plain_password = payload.password or generate_token(12)
    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(plain_password),
        role=payload.role,
        is_verified=payload.is_verified,
        is_active=True,
    )
    db.add(user)
    db.flush()

    record_audit(
        db,
        "admin.user_created",
        actor_id=actor.id,
        target_type="user",
        target_id=user.id,
        metadata={"role": user.role.value, "email": user.email},
        ip_address=ip_address,
    )
    if payload.send_invite_email:
        email_service.send_welcome_invite_email(
            db,
            recipient=user.email,
            full_name=user.full_name,
            role=user.role.value,
            temporary_password=plain_password if payload.password is None else None,
        )
    db.commit()
    db.refresh(user)
    return user


def update_user_by_admin(
    db: Session,
    *,
    user_id: str,
    payload: AdminUpdateUserRequest,
    actor: User,
    ip_address: str | None,
) -> User:
    """Update a user's metadata, role, verification, or active status."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if user.id == actor.id and payload.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own administrator account.",
        )
    if user.id == actor.id and payload.role is not None and payload.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot remove administrator privileges from your own account.",
        )

    changes: dict[str, object] = {}
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
        changes["full_name"] = user.full_name
    if payload.role is not None:
        user.role = payload.role
        changes["role"] = user.role.value
    if payload.is_active is not None:
        user.is_active = payload.is_active
        changes["is_active"] = user.is_active
    if payload.is_verified is not None:
        user.is_verified = payload.is_verified
        changes["is_verified"] = user.is_verified

    record_audit(
        db,
        "admin.user_updated",
        actor_id=actor.id,
        target_type="user",
        target_id=user.id,
        metadata=changes,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(user)
    return user


def delete_user_by_admin(
    db: Session, *, user_id: str, actor: User, ip_address: str | None
) -> None:
    """Delete a non-self user account."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if user.id == actor.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own administrator account.",
        )
    deleted_email = user.email
    deleted_role = user.role.value
    db.delete(user)
    record_audit(
        db,
        "admin.user_deleted",
        actor_id=actor.id,
        target_type="user",
        target_id=user_id,
        metadata={"email": deleted_email, "role": deleted_role},
        ip_address=ip_address,
    )
    db.commit()


def bulk_import_students_csv(
    db: Session,
    *,
    csv_bytes: bytes,
    actor: User,
    ip_address: str | None,
    email_service: EmailService,
) -> CSVImportResult:
    """Bulk import student accounts from CSV (`email,full_name[,password]`)."""
    try:
        text_data = csv_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file must be UTF-8 encoded.",
        ) from exc

    reader = csv.DictReader(io.StringIO(text_data))
    if not reader.fieldnames or not {"email", "full_name"}.issubset(
        {col.strip().lower() for col in reader.fieldnames if col}
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV header must include 'email' and 'full_name' columns.",
        )

    existing_emails = set(db.scalars(select(User.email)).all())
    created_count = 0
    skipped_count = 0
    errors: list[CSVImportError] = []

    for line_no, raw_row in enumerate(reader, start=2):
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw_row.items()}
        raw_email = row.get("email", "").lower()
        full_name = row.get("full_name", "")
        raw_password = row.get("password", "")

        try:
            validated_email = str(_email_adapter.validate_python(raw_email)).lower()
        except ValidationError:
            errors.append(
                CSVImportError(line=line_no, email=raw_email or None, reason="Invalid email")
            )
            skipped_count += 1
            continue

        if len(full_name) < 2:
            errors.append(
                CSVImportError(line=line_no, email=validated_email, reason="Missing full_name")
            )
            skipped_count += 1
            continue

        if validated_email in existing_emails:
            errors.append(
                CSVImportError(line=line_no, email=validated_email, reason="Email already exists")
            )
            skipped_count += 1
            continue

        plain_pw = raw_password if len(raw_password) >= 8 else generate_token(12)
        student = User(
            email=validated_email,
            full_name=full_name[:150],
            password_hash=hash_password(plain_pw),
            role=UserRole.STUDENT,
            is_verified=True,
            is_active=True,
        )
        db.add(student)
        db.flush()
        existing_emails.add(validated_email)
        email_service.send_welcome_invite_email(
            db,
            recipient=student.email,
            full_name=student.full_name,
            role=UserRole.STUDENT.value,
            temporary_password=plain_pw if not raw_password else None,
        )
        created_count += 1

    record_audit(
        db,
        "admin.csv_import",
        actor_id=actor.id,
        target_type="user_batch",
        metadata={"created_count": created_count, "skipped_count": skipped_count},
        ip_address=ip_address,
    )
    db.commit()
    return CSVImportResult(
        created_count=created_count, skipped_count=skipped_count, errors=errors
    )


def update_platform_settings(
    db: Session,
    *,
    payload: PlatformSettingsUpdate,
    actor: User,
    ip_address: str | None,
) -> PlatformSettings:
    """Update singleton platform settings and log audit trail."""
    row = get_or_create_platform_settings(db)
    row.enabled_languages = payload.enabled_languages
    row.max_time_ms = payload.max_time_ms
    row.max_memory_kb = payload.max_memory_kb
    row.ai_enabled = payload.ai_enabled
    row.smtp_from = payload.smtp_from.strip() if payload.smtp_from else None
    row.smtp_enabled = payload.smtp_enabled

    record_audit(
        db,
        "admin.settings_updated",
        actor_id=actor.id,
        target_type="platform_settings",
        target_id="1",
        metadata={
            "enabled_languages": row.enabled_languages,
            "max_time_ms": row.max_time_ms,
            "max_memory_kb": row.max_memory_kb,
            "ai_enabled": row.ai_enabled,
            "smtp_enabled": row.smtp_enabled,
        },
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(row)
    return row


def list_audit_logs(
    db: Session, *, action: str | None = None, limit: int = 100
) -> list[AuditLog]:
    """Return newest audit logs, optionally filtered by action prefix."""
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(min(limit, 500))
    if action:
        stmt = stmt.where(AuditLog.action.like(f"%{action.strip()}%"))
    return list(db.scalars(stmt).all())


def probe_system_health(db: Session, settings: Settings) -> dict[str, ComponentHealth]:
    """Probe database, Redis, and runner service health."""
    components: dict[str, ComponentHealth] = {}

    try:
        db.execute(text("SELECT 1"))
        components["database"] = ComponentHealth(status="healthy")
    except Exception as exc:  # noqa: BLE001
        components["database"] = ComponentHealth(status="unhealthy", detail=str(exc))

    if not settings.redis_url:
        components["redis"] = ComponentHealth(status="not_configured")
    else:
        try:
            client = redis.Redis.from_url(settings.redis_url, socket_timeout=1.5)
            client.ping()
            components["redis"] = ComponentHealth(status="healthy")
        except Exception as exc:  # noqa: BLE001
            components["redis"] = ComponentHealth(status="unhealthy", detail=str(exc))

    if not settings.runner_url:
        components["runner"] = ComponentHealth(status="not_configured")
    else:
        try:
            resp = httpx.get(
                f"{settings.runner_url.rstrip('/')}/health",
                timeout=httpx.Timeout(1.0, connect=0.5),
            )
            if resp.status_code == 200:
                components["runner"] = ComponentHealth(status="healthy")
            else:
                components["runner"] = ComponentHealth(
                    status="degraded", detail=f"HTTP {resp.status_code}"
                )
        except Exception:  # noqa: BLE001
            components["runner"] = ComponentHealth(
                status="pending_phase_3", detail="Runner service unreachable (Phase 3)."
            )

    return components


def get_system_status(db: Session, settings: Settings) -> SystemStatusResponse:
    """Aggregate component health, user counts, email counts, and queue counters."""
    components = probe_system_health(db, settings)

    role_rows = db.execute(select(User.role, func.count(User.id)).group_by(User.role)).all()
    user_counts = {role.value: 0 for role in UserRole}
    for role, count in role_rows:
        user_counts[role.value] = int(count)

    email_rows = db.execute(
        select(EmailLog.status, func.count(EmailLog.id)).group_by(EmailLog.status)
    ).all()
    email_counts = {st.value: 0 for st in EmailStatus}
    for st, count in email_rows:
        email_counts[st.value] = int(count)

    # Submission queue counters populated in Phase 3/4 when submissions table is added
    submission_counts = {"queued": 0, "running": 0, "failed": 0}

    return SystemStatusResponse(
        components=components,
        user_counts=user_counts,
        submission_counts=submission_counts,
        email_counts=email_counts,
    )
