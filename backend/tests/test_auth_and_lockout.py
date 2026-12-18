"""Tests for registration, verification, separate Admin login, lockout, reset, and CSRF."""

import re

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.audit import AuditLog
from app.models.user import User
from app.services.email import FakeEmailTransport
from tests.conftest import login_and_get_csrf


def test_register_verify_and_login_flow(
    client: TestClient, fake_transport: FakeEmailTransport
) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "newstudent@ocj.example.com",
            "full_name": "New Student",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201
    assert reg.json()["is_verified"] is False
    assert len(fake_transport.sent_messages) == 1

    # Unverified login must be blocked
    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": "newstudent@ocj.example.com", "password": "StrongPassword123!"},
    )
    assert blocked.status_code == 403

    # Extract verification token from captured email
    email_body = fake_transport.sent_messages[0].body
    match = re.search(r"Verification token:\s*(\S+)", email_body)
    assert match is not None
    token = match.group(1)

    verify = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert verify.status_code == 200

    # Reusing the same token fails
    reuse = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert reuse.status_code == 400

    # Verified login succeeds and /me returns user
    csrf = login_and_get_csrf(client, "newstudent@ocj.example.com", "StrongPassword123!")
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "newstudent@ocj.example.com"

    # Logout requires CSRF token
    no_csrf = client.post("/api/v1/auth/logout")
    assert no_csrf.status_code == 403

    logout = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf})
    assert logout.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_separate_admin_portal_enforcement(
    client: TestClient, seeded_users: dict[str, User]
) -> None:
    # Admin cannot sign in on standard /api/v1/auth/login
    resp_std = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@ocj.example.com", "password": "AdminPass123!"},
    )
    assert resp_std.status_code == 403

    # Teacher and Student cannot sign in on /api/v1/admin/login
    for email, pw in [
        ("teacher@ocj.example.com", "TeacherPass123!"),
        ("student@ocj.example.com", "StudentPass123!"),
    ]:
        resp_adm = client.post("/api/v1/admin/login", json={"email": email, "password": pw})
        assert resp_adm.status_code == 403

    # Admin succeeds on /api/v1/admin/login
    csrf = login_and_get_csrf(client, "admin@ocj.example.com", "AdminPass123!", admin=True)
    assert len(csrf) > 10
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["role"] == "admin"


def test_login_lockout_after_repeated_failures(
    client: TestClient, db_session: Session, seeded_users: dict[str, User]
) -> None:
    # Max attempts in test_settings is 3
    r1 = client.post(
        "/api/v1/auth/login",
        json={"email": "student@ocj.example.com", "password": "WrongPassword!"},
    )
    assert r1.status_code == 401

    r2 = client.post(
        "/api/v1/auth/login",
        json={"email": "student@ocj.example.com", "password": "WrongPassword!"},
    )
    assert r2.status_code == 401

    # 3rd failure triggers lockout (429)
    r3 = client.post(
        "/api/v1/auth/login",
        json={"email": "student@ocj.example.com", "password": "WrongPassword!"},
    )
    assert r3.status_code == 429

    # Subsequent attempt even with correct password remains locked
    r4 = client.post(
        "/api/v1/auth/login",
        json={"email": "student@ocj.example.com", "password": "StudentPass123!"},
    )
    assert r4.status_code == 429

    locked_logs = (
        db_session.query(AuditLog).filter(AuditLog.action == "auth.login_locked").all()
    )
    assert len(locked_logs) >= 1


def test_password_reset_revokes_existing_sessions(
    client: TestClient, seeded_users: dict[str, User], fake_transport: FakeEmailTransport
) -> None:
    login_and_get_csrf(client, "student@ocj.example.com", "StudentPass123!")
    assert client.get("/api/v1/auth/me").status_code == 200

    req = client.post(
        "/api/v1/auth/forgot-password", json={"email": "student@ocj.example.com"}
    )
    assert req.status_code == 200
    assert len(fake_transport.sent_messages) == 1

    match = re.search(r"Reset token:\s*(\S+)", fake_transport.sent_messages[0].body)
    assert match is not None
    reset_token = match.group(1)

    confirm = client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "BrandNewPassword456!"},
    )
    assert confirm.status_code == 200

    # Existing session must now be revoked
    assert client.get("/api/v1/auth/me").status_code == 401

    # New password works
    login_and_get_csrf(client, "student@ocj.example.com", "BrandNewPassword456!")
    assert client.get("/api/v1/auth/me").status_code == 200

