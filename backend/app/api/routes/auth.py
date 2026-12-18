"""Authentication routes for Student/Teacher accounts."""

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.deps import (
    get_client_ip,
    get_current_user,
    get_email_service,
    get_lockout_store,
    verify_csrf,
)
from app.core.rate_limit import LoginLockoutStore
from app.db.session import get_db
from app.models.user import User, UserSession
from app.schemas.auth import (
    AuthResponse,
    ForgotPasswordRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    UserPublic,
    VerifyEmailRequest,
)
from app.services import auth_service
from app.services.email import EmailService

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def set_auth_cookies(
    response: Response, *, raw_session: str, csrf_token: str, settings: Settings
) -> None:
    """Attach HttpOnly session cookie and readable CSRF cookie."""
    max_age = settings.session_ttl_hours * 3600
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_session,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=max_age,
        path="/",
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        httponly=False,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=max_age,
        path="/",
    )


def clear_auth_cookies(response: Response, *, settings: Settings) -> None:
    """Clear session and CSRF cookies on logout."""
    response.delete_cookie(key=settings.session_cookie_name, path="/")
    response.delete_cookie(key=settings.csrf_cookie_name, path="/")


@router.post("/register", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
    email_service: EmailService = Depends(get_email_service),
) -> UserPublic:
    """Register a new student account and send verification email."""
    user = auth_service.register_student(
        db,
        email=payload.email,
        full_name=payload.full_name,
        password=payload.password,
        ip_address=get_client_ip(request),
        email_service=email_service,
    )
    return UserPublic.model_validate(user)


@router.post("/verify-email", response_model=MessageResponse)
def verify_email(
    payload: VerifyEmailRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Verify a user's email address with a single-use token."""
    auth_service.verify_email_token(
        db, raw_token=payload.token, ip_address=get_client_ip(request)
    )
    return MessageResponse(message="Email verified successfully. You can now sign in.")


@router.post("/login", response_model=AuthResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    lockout_store: LoginLockoutStore = Depends(get_lockout_store),
) -> AuthResponse:
    """Authenticate a Student or Teacher account (rejects Admin accounts)."""
    user, raw_session, csrf_token = auth_service.authenticate_user(
        db,
        email=payload.email,
        password=payload.password,
        require_admin=False,
        ip_address=get_client_ip(request),
        user_agent=request.headers.get("user-agent"),
        settings=settings,
        lockout_store=lockout_store,
    )
    set_auth_cookies(response, raw_session=raw_session, csrf_token=csrf_token, settings=settings)
    return AuthResponse(
        user=UserPublic.model_validate(user),
        csrf_token=csrf_token,
        message="Signed in successfully.",
    )


@router.post("/logout", response_model=MessageResponse)
def logout(
    request: Request,
    response: Response,
    session: UserSession = Depends(verify_csrf),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MessageResponse:
    """Revoke current authenticated session."""
    auth_service.logout_session(db, session=session, ip_address=get_client_ip(request))
    clear_auth_cookies(response, settings=settings)
    return MessageResponse(message="Signed out.")


@router.post("/forgot-password", response_model=MessageResponse)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
    email_service: EmailService = Depends(get_email_service),
) -> MessageResponse:
    """Request a password reset email without leaking account existence."""
    auth_service.request_password_reset(
        db,
        email=payload.email,
        ip_address=get_client_ip(request),
        email_service=email_service,
    )
    return MessageResponse(
        message="If an active account exists for that email, reset instructions were sent."
    )


@router.post("/reset-password", response_model=MessageResponse)
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Reset user password and revoke all active sessions."""
    auth_service.confirm_password_reset(
        db,
        raw_token=payload.token,
        new_password=payload.new_password,
        ip_address=get_client_ip(request),
    )
    return MessageResponse(message="Password updated successfully. Please sign in again.")


@router.get("/me", response_model=UserPublic)
def me(current_user: User = Depends(get_current_user)) -> UserPublic:
    """Return currently authenticated user's profile."""
    return UserPublic.model_validate(current_user)

