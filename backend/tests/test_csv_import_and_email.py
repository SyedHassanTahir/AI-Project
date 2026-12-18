"""Tests for CSV student bulk import and non-blocking email failure handling."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.email_log import EmailLog, EmailStatus
from app.models.user import User
from app.services.email import FakeEmailTransport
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
