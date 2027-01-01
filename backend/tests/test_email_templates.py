"""Tests covering all 6 mandatory email templates and failure non-blocking (TEST-07)."""

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.email_log import EmailLog, EmailStatus
from app.services.email import EmailService, FakeEmailTransport


def test_all_six_email_types_sent_and_logged(db_session: Session) -> None:
    transport = FakeEmailTransport()
    svc = EmailService(transport, Settings())

    svc.send_welcome_invite_email(
        db_session,
        recipient="student@ocj.example.com",
        full_name="Alice",
        role="student",
        temporary_password="TempPass123!",
    )
    svc.send_verification_email(
        db_session,
        recipient="student@ocj.example.com",
        full_name="Alice",
        token="verify-token-abc",
    )
    svc.send_password_reset_email(
        db_session,
        recipient="student@ocj.example.com",
        full_name="Alice",
        token="reset-token-xyz",
    )
    svc.send_test_assigned_email(
        db_session,
        recipient="student@ocj.example.com",
        full_name="Alice",
        test_title="Midterm Practice Contest",
        test_id="test-1",
    )
    svc.send_submission_received_email(
        db_session,
        recipient="student@ocj.example.com",
        full_name="Alice",
        problem_title="Sum of Two Integers",
        submission_id="sub-123",
        verdict="Accepted",
    )
    svc.send_results_released_email(
        db_session,
        recipient="student@ocj.example.com",
        full_name="Alice",
        test_title="Midterm Practice Contest",
        test_id="test-1",
    )
    db_session.commit()

    assert len(transport.sent_messages) == 6
    logs = db_session.query(EmailLog).all()
    assert len(logs) == 6
    assert all(log.status == EmailStatus.SENT for log in logs)
    assert all(log.attempts == 1 for log in logs)
    email_types = {log.email_type for log in logs}
    assert email_types == {
        "account_invitation",
        "email_verification",
        "password_reset",
        "test_assigned",
        "submission_received",
        "results_released",
    }


def test_submission_email_failure_retries_and_logs_without_raising(db_session: Session) -> None:
    transport = FakeEmailTransport(should_fail=True, failure_message="Mail relay down")
    svc = EmailService(transport, Settings())

    log = svc.send_submission_received_email(
        db_session,
        recipient="student@ocj.example.com",
        full_name="Alice",
        problem_title="Sum of Two Integers",
        submission_id="sub-fail",
        verdict="Wrong Answer",
    )
    db_session.commit()

    assert log.status == EmailStatus.FAILED
    assert log.attempts == 3
    assert "Mail relay down" in (log.last_error or "")
