"""Shared pytest fixtures with isolated SQLite DB, fake email transport, and lockout store."""

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.deps import get_email_service, get_lockout_store
from app.core.rate_limit import InMemoryLockoutStore
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.models.settings import PlatformSettings
from app.models.user import User, UserRole
from app.services.email import EmailService, FakeEmailTransport


@pytest.fixture()
def test_settings() -> Settings:
    return Settings(
        app_env="test",
        database_url="sqlite:///./test_unused.db",
        redis_url="",
        cookie_secure=False,
        login_max_attempts=3,
        login_lockout_seconds=60,
        admin_email="admin@ocj.example.com",
        admin_password="AdminStrongPassword123!",
        email_transport="fake",
    )


@pytest.fixture()
def db_session(tmp_path: Path) -> Generator[Session, None, None]:
    db_file = tmp_path / "test.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def fake_transport() -> FakeEmailTransport:
    return FakeEmailTransport()


@pytest.fixture()
def lockout_store() -> InMemoryLockoutStore:
    return InMemoryLockoutStore()


@pytest.fixture()
def client(
    db_session: Session,
    test_settings: Settings,
    fake_transport: FakeEmailTransport,
    lockout_store: InMemoryLockoutStore,
) -> Generator[TestClient, None, None]:
    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        yield db_session

    def _override_settings() -> Settings:
        return test_settings

    def _override_email() -> EmailService:
        return EmailService(transport=fake_transport, settings=test_settings)

    def _override_lockout() -> InMemoryLockoutStore:
        return lockout_store

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_settings] = _override_settings
    app.dependency_overrides[get_email_service] = _override_email
    app.dependency_overrides[get_lockout_store] = _override_lockout

    with TestClient(app) as c:
        yield c


@pytest.fixture()
def seeded_users(db_session: Session) -> dict[str, User]:
    admin = User(
        email="admin@ocj.example.com",
        full_name="System Admin",
        password_hash=hash_password("AdminPass123!"),
        role=UserRole.ADMIN,
        is_verified=True,
        is_active=True,
    )
    teacher = User(
        email="teacher@ocj.example.com",
        full_name="Prof Teacher",
        password_hash=hash_password("TeacherPass123!"),
        role=UserRole.TEACHER,
        is_verified=True,
        is_active=True,
    )
    student = User(
        email="student@ocj.example.com",
        full_name="Alice Student",
        password_hash=hash_password("StudentPass123!"),
        role=UserRole.STUDENT,
        is_verified=True,
        is_active=True,
    )
    db_session.add_all([admin, teacher, student, PlatformSettings(id=1)])
    db_session.commit()
    return {"admin": admin, "teacher": teacher, "student": student}


def login_and_get_csrf(
    client: TestClient, email: str, password: str, *, admin: bool = False
) -> str:
    url = "/api/v1/admin/login" if admin else "/api/v1/auth/login"
    resp = client.post(url, json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["csrf_token"]
