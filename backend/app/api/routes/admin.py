"""Admin authentication, user CRUD, CSV import, platform settings, audit log, and status."""

from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.api.routes.auth import set_auth_cookies
from app.core.config import Settings, get_settings
from app.core.deps import (
    get_client_ip,
    get_email_service,
    get_lockout_store,
    require_admin,
    verify_csrf,
)
from app.core.rate_limit import LoginLockoutStore
from app.db.session import get_db
from app.models.user import User, UserRole
from app.schemas.admin import (
    AdminCreateUserRequest,
    AdminUpdateUserRequest,
    AuditLogRead,
    CSVImportResult,
    PlatformSettingsRead,
    PlatformSettingsUpdate,
    SystemStatusResponse,
)
from app.schemas.auth import AuthResponse, LoginRequest, MessageResponse, UserPublic
from app.services import admin_service, auth_service
from app.services.email import EmailService

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@router.post("/login", response_model=AuthResponse)
def admin_login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    lockout_store: LoginLockoutStore = Depends(get_lockout_store),
) -> AuthResponse:
    """Separate Admin login portal endpoint (rejects non-Admin credentials)."""
    user, raw_session, csrf_token = auth_service.authenticate_user(
        db,
        email=payload.email,
        password=payload.password,
        require_admin=True,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
        settings=settings,
        lockout_store=lockout_store,
    )
    set_auth_cookies(response, raw_session=raw_session, csrf_token=csrf_token, settings=settings)
    return AuthResponse(
        user=UserPublic.model_validate(user),
        csrf_token=csrf_token,
        message="Administrator signed in.",
    )


@router.get("/users", response_model=list[UserPublic])
def list_users(
    role: UserRole | None = Query(default=None),
    search: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[UserPublic]:
    """List platform users (Admin only)."""
    users = admin_service.list_users(db, role=role, search=search, is_active=is_active)
    return [UserPublic.model_validate(u) for u in users]


@router.post("/users", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: AdminCreateUserRequest,
    request: Request,
    admin: User = Depends(require_admin),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
    email_service: EmailService = Depends(get_email_service),
) -> UserPublic:
    """Create a Teacher, Student, or Admin account (Admin only)."""
    user = admin_service.create_user_by_admin(
        db,
        payload=payload,
        actor=admin,
        ip_address=get_client_ip(request),
        email_service=email_service,
    )
    return UserPublic.model_validate(user)


@router.patch("/users/{user_id}", response_model=UserPublic)
def update_user(
    user_id: str,
    payload: AdminUpdateUserRequest,
    request: Request,
    admin: User = Depends(require_admin),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> UserPublic:
    """Edit user metadata, role, verification, or active status (Admin only)."""
    user = admin_service.update_user_by_admin(
        db,
        user_id=user_id,
        payload=payload,
        actor=admin,
        ip_address=get_client_ip(request),
    )
    return UserPublic.model_validate(user)


@router.delete("/users/{user_id}", response_model=MessageResponse)
def delete_user(
    user_id: str,
    request: Request,
    admin: User = Depends(require_admin),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Delete a user account (Admin only, self-deletion blocked)."""
    admin_service.delete_user_by_admin(
        db, user_id=user_id, actor=admin, ip_address=get_client_ip(request)
    )
    return MessageResponse(message="User deleted.")


@router.post("/users/import-csv", response_model=CSVImportResult)
async def import_students_csv(
    request: Request,
    file: UploadFile = File(...),
    admin: User = Depends(require_admin),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
    email_service: EmailService = Depends(get_email_service),
) -> CSVImportResult:
    """Bulk import student accounts from an uploaded CSV file (Admin only)."""
    raw_bytes = await file.read()
    return admin_service.bulk_import_students_csv(
        db,
        csv_bytes=raw_bytes,
        actor=admin,
        ip_address=get_client_ip(request),
        email_service=email_service,
    )


@router.get("/settings", response_model=PlatformSettingsRead)
def get_platform_settings(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> PlatformSettingsRead:
    """Fetch platform configuration (Admin only)."""
    row = admin_service.get_or_create_platform_settings(db)
    return PlatformSettingsRead.model_validate(row)


@router.put("/settings", response_model=PlatformSettingsRead)
def update_platform_settings(
    payload: PlatformSettingsUpdate,
    request: Request,
    admin: User = Depends(require_admin),
    _csrf: object = Depends(verify_csrf),
    db: Session = Depends(get_db),
) -> PlatformSettingsRead:
    """Update enabled languages, limits, AI toggle, and SMTP settings (Admin only)."""
    row = admin_service.update_platform_settings(
        db, payload=payload, actor=admin, ip_address=get_client_ip(request)
    )
    return PlatformSettingsRead.model_validate(row)


@router.get("/audit-logs", response_model=list[AuditLogRead])
def get_audit_logs(
    action: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[AuditLogRead]:
    """List security and operational audit logs (Admin only)."""
    entries = admin_service.list_audit_logs(db, action=action, limit=limit)
    return [AuditLogRead.model_validate(entry) for entry in entries]


@router.get("/system/status", response_model=SystemStatusResponse)
def system_status(
    _admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SystemStatusResponse:
    """Return system component health and queue/user/email counts (Admin only)."""
    return admin_service.get_system_status(db, settings)

