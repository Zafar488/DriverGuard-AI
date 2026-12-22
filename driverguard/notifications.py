from __future__ import annotations

import logging
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from enum import StrEnum

from config import EMAIL_SETTINGS, EmailSettings

logger = logging.getLogger("driveguard.notifications")


class NotificationMode(StrEnum):
    EMAIL = "email"
    CONSOLE = "console"


class NotificationStatus(StrEnum):
    SENT = "SENT"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


@dataclass(frozen=True)
class NotificationResult:
    status: NotificationStatus
    recipient: str
    error: str | None = None


class EmailProvider:
    def __init__(self, settings: EmailSettings = EMAIL_SETTINGS) -> None:
        self.settings = settings

    def send(self, subject: str, body: str, recipient: str) -> NotificationResult:
        if recipient not in self.settings.emergency_contacts:
            return NotificationResult(
                NotificationStatus.SKIPPED,
                recipient,
                "Recipient is not configured as an emergency contact",
            )
        if not self.settings.enabled:
            return NotificationResult(
                NotificationStatus.SKIPPED,
                recipient,
                "Email mode is disabled or SMTP configuration is incomplete",
            )
        message = EmailMessage()
        message["Subject"] = subject
        message["From"] = self.settings.sender
        message["To"] = recipient
        message.set_content(body)
        try:
            context = ssl.create_default_context()
            with smtplib.SMTP(
                self.settings.host,
                self.settings.port,
                timeout=self.settings.timeout_seconds,
            ) as smtp:
                smtp.starttls(context=context)
                smtp.login(self.settings.username, self.settings.password)
                smtp.send_message(message)
            return NotificationResult(NotificationStatus.SENT, recipient)
        except (OSError, smtplib.SMTPException) as exc:
            logger.error("SMTP notification failed for configured contact %s: %s", recipient, exc)
            return NotificationResult(NotificationStatus.FAILED, recipient, str(exc))


def send_notification(
    subject: str,
    body: str,
    recipient: str,
    provider: EmailProvider | None = None,
    settings: EmailSettings = EMAIL_SETTINGS,
) -> NotificationResult:
    if recipient not in settings.emergency_contacts:
        return NotificationResult(
            NotificationStatus.SKIPPED,
            recipient,
            "Recipient is not configured as an emergency contact",
        )
    if settings.mode == NotificationMode.EMAIL:
        return (provider or EmailProvider(settings)).send(subject, body, recipient)
    if settings.mode == NotificationMode.CONSOLE:
        logger.warning("Emergency notification for %s: %s", recipient, subject)
        return NotificationResult(NotificationStatus.SENT, recipient)
    return NotificationResult(NotificationStatus.SKIPPED, recipient, "Unknown notification mode")


def send_emergency_email(
    subject: str,
    body: str,
    recipient: str,
    settings: EmailSettings = EMAIL_SETTINGS,
) -> bool:
    """Compatibility wrapper retained for existing callers."""
    return send_notification(subject, body, recipient, settings=settings).status == NotificationStatus.SENT
