"""Tests for idempotent essentials/demo database seeding and missing secret guard."""

import pytest
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.settings import PlatformSettings
from app.models.user import User, UserRole
from app.seed import SeederConfigurationError, seed_demo, seed_essentials


def test_seeder_refuses_missing_admin_password(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("ADMIN_PASSWORD", raising=False)
    settings = Settings(admin_email="admin@ocj.example.com", admin_password="")
    with pytest.raises(SeederConfigurationError):
        seed_essentials(db_session, settings)


def test_seeder_essentials_and_demo_are_idempotent(
    db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ADMIN_EMAIL", "admin@ocj.example.com")
    monkeypatch.setenv("ADMIN_PASSWORD", "EnvAdminPass123!")
    monkeypatch.setenv("DEMO_USER_PASSWORD", "EnvDemoPass123!")
    settings = Settings(admin_email="admin@ocj.example.com", admin_password="EnvAdminPass123!")

    first = seed_essentials(db_session, settings)
    assert first == {"admins_created": 1, "settings_created": 1}

    second = seed_essentials(db_session, settings)
    assert second == {"admins_created": 0, "settings_created": 0}
    assert db_session.query(User).filter(User.role == UserRole.ADMIN).count() == 1
    assert db_session.query(PlatformSettings).count() == 1

    demo1 = seed_demo(db_session, settings)
    assert demo1["demo_users_created"] == 12
    demo2 = seed_demo(db_session, settings)
    assert demo2["demo_users_created"] == 0

