"""Authentication, registration, email verification, and password reset service."""

from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.rate_limit import LoginLockoutStore
from app.core.security import generate_token, hash_password, hash_token, verify_password
from app.db.base import utc_now
from app.models.user import AuthToken, AuthTokenType, User, UserRole, UserSession
from app.services.audit import record_audit
from app.services.email import EmailService


def _as_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes returned by SQLite to UTC-aware."""
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=UTC)


def _lockout_key(email: str, ip_address: str | None) -> str:
    return f"{email.strip().lower()}:{ip_address or 'unknown'}"


def register_student(
    db: Session,
    *,
    email: str,
    full_name: str,
    password: str,
    ip_address: str | None,
    email_service: EmailService,
) -> User:
    """Register a new unverified student account and dispatch verification email."""
    normalized_email = email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=normalized_email,
        full_name=full_name.strip(),
        password_hash=hash_password(password),
        role=UserRole.STUDENT,
        is_verified=False,
        is_active=True,
    )
    db.add(user)
    db.flush()

    raw_token = generate_token(32)
    token_row = AuthToken(
        user_id=user.id,
        token_type=AuthTokenType.EMAIL_VERIFY,
        token_hash=hash_token(raw_token),
        expires_at=utc_now() + timedelta(hours=24),
    )
    db.add(token_row)
    record_audit(
        db,
        "auth.student_registered",
        actor_id=user.id,
        target_type="user",
        target_id=user.id,
        ip_address=ip_address,
    )
    email_service.send_verification_email(
        db, recipient=user.email, full_name=user.full_name, token=raw_token
    )
    db.commit()
    db.refresh(user)
    return user


def verify_email_token(db: Session, *, raw_token: str, ip_address: str | None) -> User:
    """Consume a single-use email verification token."""
    token_row = db.scalar(
        select(AuthToken).where(
            AuthToken.token_hash == hash_token(raw_token),
            AuthToken.token_type == AuthTokenType.EMAIL_VERIFY,
        )
    )
    if token_row is None or token_row.used_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or already used verification token.",
        )
    if _as_utc(token_row.expires_at) < utc_now():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification token has expired.",
        )

    user = db.get(User, token_row.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    now = utc_now()
    user.is_verified = True
    token_row.used_at = now
    record_audit(
        db,
        "auth.email_verified",
        actor_id=user.id,
        target_type="user",
        target_id=user.id,
        ip_address=ip_address,
    )
    db.commit()
    db.refresh(user)
    return user


def authenticate_user(
    db: Session,
    *,
    email: str,
    password: str,
    require_admin: bool,
    ip_address: str | None,
    user_agent: str | None,
    settings: Settings,
    lockout_store: LoginLockoutStore,
) -> tuple[User, str, str]:
    """Authenticate a user and enforce separate Admin vs standard portal + lockout."""
    normalized_email = email.strip().lower()
    key = _lockout_key(normalized_email, ip_address)

    remaining = lockout_store.get_lockout_remaining(key)
    if remaining > 0:
        record_audit(
            db,
            "auth.login_locked",
            metadata={"email": normalized_email, "require_admin": require_admin},
            ip_address=ip_address,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed login attempts. Try again in {remaining} seconds.",
        )

    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not verify_password(password, user.password_hash):
        attempts, is_locked = lockout_store.record_failure(
            key, settings.login_max_attempts, settings.login_lockout_seconds
        )
        record_audit(
            db,
            "auth.login_failed",
            actor_id=user.id if user else None,
            metadata={"email": normalized_email, "attempts": attempts, "locked": is_locked},
            ip_address=ip_address,
        )
        db.commit()
        if is_locked:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Account temporarily locked due to repeated failed logins.",
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        record_audit(
            db,
            "auth.login_inactive_denied",
            actor_id=user.id,
            ip_address=ip_address,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated.",
        )

    if require_admin and user.role != UserRole.ADMIN:
        record_audit(
            db,
            "auth.admin_portal_denied",
            actor_id=user.id,
            ip_address=ip_address,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator privileges required for this login portal.",
        )

    if not require_admin and user.role == UserRole.ADMIN:
        record_audit(
            db,
            "auth.admin_wrong_portal",
            actor_id=user.id,
            ip_address=ip_address,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrators must sign in through the dedicated /admin/login portal.",
        )

    if not user.is_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Please verify your email address before signing in.",
        )

    lockout_store.clear(key)

    raw_session = generate_token(32)
    csrf_token = generate_token(24)
    session_row = UserSession(
        user_id=user.id,
        token_hash=hash_token(raw_session),
        csrf_token=csrf_token,
        ip_address=ip_address,
        user_agent=(user_agent or "")[:512] or None,
        expires_at=utc_now() + timedelta(hours=settings.session_ttl_hours),
    )
    db.add(session_row)
    record_audit(
        db,
        "auth.login_success",
        actor_id=user.id,
        target_type="user",
        target_id=user.id,
        metadata={"role": user.role.value, "portal": "admin" if require_admin else "standard"},
        ip_address=ip_address,
    )
    db.commit()
    return user, raw_session, csrf_token


def logout_session(db: Session, *, session: UserSession, ip_address: str | None) -> None:
    """Revoke the current server-side session."""
    session.revoked_at = utc_now()
    record_audit(
        db,
        "auth.logout",
        actor_id=session.user_id,
        target_type="session",
        target_id=session.id,
        ip_address=ip_address,
    )
    db.commit()


def request_password_reset(
    db: Session,
    *,
    email: str,
    ip_address: str | None,
    email_service: EmailService,
) -> None:
    """Generate a single-use password reset token and email it if account exists."""
    normalized_email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    if user is None or not user.is_active:
        return

    raw_token = generate_token(32)
    token_row = AuthToken(
        user_id=user.id,
        token_type=AuthTokenType.PASSWORD_RESET,
        token_hash=hash_token(raw_token),
        expires_at=utc_now() + timedelta(hours=1),
    )
    db.add(token_row)
    record_audit(
        db,
        "auth.password_reset_requested",
        actor_id=user.id,
        ip_address=ip_address,
    )
    email_service.send_password_reset_email(
        db, recipient=user.email, full_name=user.full_name, token=raw_token
    )
    db.commit()


def confirm_password_reset(
    db: Session, *, raw_token: str, new_password: str, ip_address: str | None
) -> None:
    """Consume reset token, update password, and revoke all existing sessions."""
    token_row = db.scalar(
        select(AuthToken).where(
            AuthToken.token_hash == hash_token(raw_token),
            AuthToken.token_type == AuthTokenType.PASSWORD_RESET,
        )
    )
    if token_row is None or token_row.used_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or already used password reset token.",
        )
    if _as_utc(token_row.expires_at) < utc_now():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset token has expired.",
        )

    user = db.get(User, token_row.user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    now = utc_now()
    user.password_hash = hash_password(new_password)
    token_row.used_at = now
    db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    record_audit(
        db,
        "auth.password_reset_completed",
        actor_id=user.id,
        target_type="user",
        target_id=user.id,
        ip_address=ip_address,
    )
    db.commit()

