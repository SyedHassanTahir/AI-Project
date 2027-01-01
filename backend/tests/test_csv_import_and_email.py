"""Tests for CSV student bulk import and non-blocking email failure handling."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.email_log import EmailLog, EmailStatus
from app.models.settings import PlatformSettings
from app.models.user import User
from app.services.email import EmailService, FakeEmailTransport
from tests.conftest import login_and_get_csrf


def test_admin_bulk_csv_import(
    client: TestClient,
    seeded_users: dict[str, User],
    fake_transport: FakeEmailTransport,
) -> None:
    csrf = login_and_get_csrf(client, "admin@ocj.example.com", "AdminPass123!", admin=True)
    csv_content = (
        b"email,full_name,password\n"
        b"csv1@ocj.example.com,CSV Student One,ValidPass123!\n"
        b"csv2@ocj.example.com,CSV Student Two,\n"
        b"student@ocj.example.com,Duplicate Student,\n"
        b"not-an-email,Bad Email,\n"
    )

    resp = client.post(
        "/api/v1/admin/users/import-csv",
        files={"file": ("students.csv", csv_content, "text/csv")},
        headers={"X-CSRF-Token": csrf},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["created_count"] == 2
    assert data["skipped_count"] == 2
    assert len(data["errors"]) == 2
    assert len(fake_transport.sent_messages) == 2


def test_email_failure_does_not_block_user_action(
    client: TestClient,
    db_session: Session,
    fake_transport: FakeEmailTransport,
) -> None:
    fake_transport.should_fail = True
    fake_transport.failure_message = "Simulated SMTP connection refused"

    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "resilient@ocj.example.com",
            "full_name": "Resilient Student",
            "password": "StrongPassword123!",
        },
    )
    assert resp.status_code == 201

    logs = (
        db_session.query(EmailLog)
        .filter(EmailLog.recipient == "resilient@ocj.example.com")
        .all()
    )
    assert len(logs) == 1
    assert logs[0].status == EmailStatus.FAILED
    assert logs[0].attempts == 3
    assert "Simulated SMTP connection refused" in (logs[0].last_error or "")


def test_email_service_templates_and_admin_smtp_disable(
    db_session: Session,
    fake_transport: FakeEmailTransport,
) -> None:
    """Verify Phase 1 email templates (verify, invite, reset) and SMTP kill-switch (TEST-07)."""
    settings = Settings(next_public_app_url="http://localhost:3000", app_name="OCJ Test")
    service = EmailService(fake_transport, settings)

    v_log = service.send_verification_email(
        db_session,
        recipient="alice@ocj.example.com",
        full_name="Alice Student",
        token="verify-tok-123",
    )
    i_log = service.send_welcome_invite_email(
        db_session,
        recipient="bob@ocj.example.com",
        full_name="Bob Teacher",
        role="teacher",
        temporary_password="TempPassword99!",
    )
    r_log = service.send_password_reset_email(
        db_session,
        recipient="alice@ocj.example.com",
        full_name="Alice Student",
        token="reset-tok-456",
    )
    assert all(log.status == EmailStatus.SENT for log in (v_log, i_log, r_log))
    assert len(fake_transport.sent_messages) == 3

    verify_msg, invite_msg, reset_msg = fake_transport.sent_messages
    assert "verify-tok-123" in verify_msg.body
    assert "/verify-email?token=verify-tok-123" in verify_msg.body
    assert "teacher" in invite_msg.body
    assert "TempPassword99!" in invite_msg.body
    assert "/reset-password?token=reset-tok-456" in reset_msg.body

    platform = db_session.get(PlatformSettings, 1)
    if platform is None:
        platform = PlatformSettings(id=1, smtp_enabled=False)
        db_session.add(platform)
    else:
        platform.smtp_enabled = False
    db_session.commit()

    disabled_log = service.send_verification_email(
        db_session,
        recipient="muted@ocj.example.com",
        full_name="Muted User",
        token="ignored-tok",
    )
    assert disabled_log.status == EmailStatus.FAILED
    assert "disabled" in (disabled_log.last_error or "").lower()
    assert len(fake_transport.sent_messages) == 3
