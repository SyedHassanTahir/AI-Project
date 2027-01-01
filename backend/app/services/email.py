"""Background-ready email service with retry and persistent EmailLog."""

import logging
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Protocol

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.base import utc_now
from app.models.email_log import EmailLog, EmailStatus
from app.models.settings import PlatformSettings

logger = logging.getLogger(__name__)


@dataclass
class SentEmailRecord:
    """In-memory email record captured by FakeEmailTransport."""

    recipient: str
    sender: str
    subject: str
    body: str


class EmailTransport(Protocol):
    """Transport abstraction for SMTP and fake test delivery."""

    def send(self, *, sender: str, recipient: str, subject: str, body: str) -> None:
        """Deliver an email or raise an exception on failure."""


class SMTPTransport:
    """Synchronous SMTP transport compatible with Mailpit and production relays."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def send(self, *, sender: str, recipient: str, subject: str, body: str) -> None:
        msg = EmailMessage()
        msg["From"] = sender
        msg["To"] = recipient
        msg["Subject"] = subject
        msg.set_content(body)

        with smtplib.SMTP(self._settings.smtp_host, self._settings.smtp_port, timeout=10) as client:
            if self._settings.smtp_tls:
                client.starttls()
            if self._settings.smtp_user and self._settings.smtp_password:
                client.login(self._settings.smtp_user, self._settings.smtp_password)
            client.send_message(msg)


class FakeEmailTransport:
    """Deterministic in-memory transport for tests and offline verification."""

    def __init__(self, *, should_fail: bool = False, failure_message: str = "SMTP error") -> None:
        self.sent_messages: list[SentEmailRecord] = []
        self.should_fail = should_fail
        self.failure_message = failure_message

    def send(self, *, sender: str, recipient: str, subject: str, body: str) -> None:
        if self.should_fail:
            raise RuntimeError(self.failure_message)
        self.sent_messages.append(
            SentEmailRecord(recipient=recipient, sender=sender, subject=subject, body=body)
        )


class EmailService:
    """Dispatches emails with bounded retries and never blocks caller flows."""

    def __init__(self, transport: EmailTransport, settings: Settings) -> None:
        self._transport = transport
        self._settings = settings

    def _resolve_sender(self, db: Session) -> tuple[str, bool]:
        platform = db.get(PlatformSettings, 1)
        if platform is not None:
            sender = platform.smtp_from or self._settings.smtp_from
            return sender, platform.smtp_enabled
        return self._settings.smtp_from, True

    def dispatch(
        self,
        db: Session,
        *,
        recipient: str,
        email_type: str,
        subject: str,
        body: str,
        max_retries: int = 3,
    ) -> EmailLog:
        """Send an email with bounded retries and persist outcome in EmailLog."""
        sender, smtp_enabled = self._resolve_sender(db)
        log = EmailLog(
            recipient=recipient,
            email_type=email_type,
            subject=subject,
            status=EmailStatus.PENDING,
            attempts=0,
        )
        db.add(log)
        db.flush()

        if not smtp_enabled:
            log.status = EmailStatus.FAILED
            log.last_error = "SMTP delivery disabled by administrator settings."
            db.flush()
            return log

        last_error: str | None = None
        for attempt in range(1, max_retries + 1):
            log.attempts = attempt
            try:
                self._transport.send(sender=sender, recipient=recipient, subject=subject, body=body)
                log.status = EmailStatus.SENT
                log.last_error = None
                log.sent_at = utc_now()
                db.flush()
                return log
            except Exception as exc:  # noqa: BLE001
                last_error = str(exc)
                logger.warning(
                    "Email delivery attempt %s/%s failed for %s (%s): %s",
                    attempt,
                    max_retries,
                    recipient,
                    email_type,
                    last_error,
                )

        log.status = EmailStatus.FAILED
        log.last_error = last_error or "Unknown email delivery error"
        db.flush()
        return log

    def send_verification_email(
        self, db: Session, *, recipient: str, full_name: str, token: str
    ) -> EmailLog:
        verify_url = f"{self._settings.next_public_app_url}/verify-email?token={token}"
        body = (
            f"Hello {full_name},\n\n"
            f"Welcome to {self._settings.app_name}.\n"
            f"Verify your email address by opening this link:\n{verify_url}\n\n"
            f"Verification token: {token}\n"
        )
        return self.dispatch(
            db,
            recipient=recipient,
            email_type="email_verification",
            subject=f"[{self._settings.app_name}] Verify your email",
            body=body,
        )

    def send_welcome_invite_email(
        self,
        db: Session,
        *,
        recipient: str,
        full_name: str,
        role: str,
        temporary_password: str | None = None,
    ) -> EmailLog:
        login_path = "/admin/login" if role == "admin" else "/login"
        login_url = f"{self._settings.next_public_app_url}{login_path}"
        pw_note = (
            f"Temporary password: {temporary_password}\nPlease change it after signing in.\n"
            if temporary_password
            else "Use your configured password to sign in.\n"
        )
        body = (
            f"Hello {full_name},\n\n"
            f"An account with role '{role}' has been created for you "
            f"on {self._settings.app_name}.\n"
            f"Sign in at: {login_url}\n{pw_note}"
        )
        return self.dispatch(
            db,
            recipient=recipient,
            email_type="account_invitation",
            subject=f"[{self._settings.app_name}] Your account is ready",
            body=body,
        )

    def send_password_reset_email(
        self, db: Session, *, recipient: str, full_name: str, token: str
    ) -> EmailLog:
        reset_url = f"{self._settings.next_public_app_url}/reset-password?token={token}"
        body = (
            f"Hello {full_name},\n\n"
            f"We received a password reset request for your {self._settings.app_name} account.\n"
            f"Reset your password using this link:\n{reset_url}\n\n"
            f"Reset token: {token}\n"
            "If you did not request this, you can safely ignore this email.\n"
        )
        return self.dispatch(
            db,
            recipient=recipient,
            email_type="password_reset",
            subject=f"[{self._settings.app_name}] Password reset instructions",
            body=body,
        )

    def send_test_assigned_email(
        self, db: Session, *, recipient: str, full_name: str, test_title: str, test_id: str
    ) -> EmailLog:
        url = f"{self._settings.next_public_app_url}/tests/{test_id}"
        body = (
            f"Hello {full_name},\n\n"
            f"You have been assigned to the test '{test_title}' on {self._settings.app_name}.\n"
            f"Open your test lobby at: {url}\n"
        )
        return self.dispatch(
            db,
            recipient=recipient,
            email_type="test_assigned",
            subject=f"[{self._settings.app_name}] Test assigned: {test_title}",
            body=body,
        )

    def send_submission_received_email(
        self,
        db: Session,
        *,
        recipient: str,
        full_name: str,
        problem_title: str,
        submission_id: str,
        verdict: str,
    ) -> EmailLog:
        body = (
            f"Hello {full_name},\n\n"
            f"Your submission ({submission_id}) for '{problem_title}' was received.\n"
            f"Execution verdict: {verdict}\n"
        )
        return self.dispatch(
            db,
            recipient=recipient,
            email_type="submission_received",
            subject=f"[{self._settings.app_name}] Submission received: {problem_title}",
            body=body,
        )

    def send_results_released_email(
        self, db: Session, *, recipient: str, full_name: str, test_title: str, test_id: str
    ) -> EmailLog:
        url = f"{self._settings.next_public_app_url}/tests/{test_id}"
        body = (
            f"Hello {full_name},\n\n"
            f"Results for '{test_title}' have been released.\n"
            f"View your scores and feedback at: {url}\n"
        )
        return self.dispatch(
            db,
            recipient=recipient,
            email_type="results_released",
            subject=f"[{self._settings.app_name}] Results released: {test_title}",
            body=body,
        )
