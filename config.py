from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent


def load_env_file(path: Path = ROOT / ".env") -> None:
    load_dotenv(path, override=False)


load_env_file()


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if not value:
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc


def _email_list(name: str) -> tuple[str, ...]:
    return tuple(value.strip() for value in os.getenv(name, "").split(",") if value.strip())


@dataclass(frozen=True)
class EmailSettings:
    host: str
    port: int
    username: str
    password: str
    sender: str
    emergency_contacts: tuple[str, ...]
    mode: str
    timeout_seconds: float = 10.0

    @property
    def enabled(self) -> bool:
        return self.mode == "email" and all((
            self.host,
            self.username,
            self.password,
            self.sender,
            self.emergency_contacts,
        ))


EMAIL_SETTINGS = EmailSettings(
    host=os.getenv("SMTP_HOST", "smtp.gmail.com"),
    port=_env_int("SMTP_PORT", 587),
    username=os.getenv("SMTP_USERNAME", ""),
    password=os.getenv("SMTP_PASSWORD", ""),
    sender=os.getenv("SMTP_SENDER", ""),
    emergency_contacts=_email_list("EMERGENCY_CONTACT_EMAILS"),
    mode=os.getenv("EMERGENCY_NOTIFICATION_MODE", "console").strip().lower(),
)
