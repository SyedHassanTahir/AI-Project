"""FastAPI dependencies for DI, authentication, CSRF, and RBAC."""

from collections.abc import Callable
from datetime import UTC

import redis
from fastapi import Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.rate_limit import InMemoryLockoutStore, LoginLockoutStore, RedisLockoutStore
from app.core.security import hash_token, verify_csrf_token
from app.db.base import utc_now
from app.db.session import get_db
from app.models.user import User, UserRole, UserSession
from app.services.ai_service import LLMClient, MockLLMProvider
from app.services.email import EmailService, FakeEmailTransport, SMTPTransport
from app.services.execution import HttpRunnerClient, RunnerClient

_in_memory_lockout = InMemoryLockoutStore()
_fake_email_transport = FakeEmailTransport()


def get_lockout_store(settings: Settings = Depends(get_settings)) -> LoginLockoutStore:
    """Return Redis lockout store when configured and reachable, else in-memory store."""
    if settings.redis_url:
        try:
            client = redis.Redis.from_url(settings.redis_url, socket_timeout=1.0)
            client.ping()
            return RedisLockoutStore(client)
        except Exception:  # noqa: BLE001
            return _in_memory_lockout
    return _in_memory_lockout


def get_email_service(settings: Settings = Depends(get_settings)) -> EmailService:
    """Return EmailService configured for SMTP or fake test transport."""
    transport = (
        _fake_email_transport
        if settings.email_transport == "fake"
        else SMTPTransport(settings)
    )
    return EmailService(transport=transport, settings=settings)


def get_runner_client(settings: Settings = Depends(get_settings)) -> RunnerClient:
    """Return HTTP client for the isolated sandboxed runner microservice."""
    return HttpRunnerClient(settings=settings)


def get_llm_client(settings: Settings = Depends(get_settings)) -> LLMClient:
    """Return LLM client (MockLLMProvider by default so tests/demos never need API keys)."""
    return MockLLMProvider(model_name=settings.ai_model or "mock-judge-v1")


def get_client_ip(request: Request) -> str | None:
    """Extract client IP address safely."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


def get_current_session(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UserSession:
    """Validate session cookie and return active UserSession."""
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    session = db.scalar(
        select(UserSession).where(UserSession.token_hash == hash_token(raw_token))
    )
    if session is None or session.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or revoked session.",
        )

    expires_at = (
        session.expires_at
        if session.expires_at.tzinfo is not None
        else session.expires_at.replace(tzinfo=UTC)
    )
    if expires_at < utc_now():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired.",
        )

    if session.user is None or not session.user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive.",
        )
    return session


def get_current_user(session: UserSession = Depends(get_current_session)) -> User:
    """Return authenticated active user."""
    return session.user


def verify_csrf(
    session: UserSession = Depends(get_current_session),
    x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
) -> UserSession:
    """Enforce CSRF header check on authenticated state-changing requests."""
    if not verify_csrf_token(session.csrf_token, x_csrf_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing CSRF token.",
        )
    return session


def require_role(*allowed_roles: UserRole) -> Callable[[User], User]:
    """Dependency factory enforcing server-side role authorization."""

    def _checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions.",
            )
        return user

    return _checker


require_admin = require_role(UserRole.ADMIN)
require_teacher = require_role(UserRole.TEACHER)
require_staff = require_role(UserRole.ADMIN, UserRole.TEACHER)
require_student = require_role(UserRole.STUDENT)
