from __future__ import annotations

import time
from typing import Any


class AlertManager:
    def __init__(self, cooldown_seconds: float = 10.0) -> None:
        self.cooldown_seconds = cooldown_seconds
        self.last_alert_at: dict[str, float] = {}
        self.active: dict[str, dict[str, Any]] = {}

    def update(self, level: str, reason: str, timestamp: float | None = None) -> dict[str, Any] | None:
        now = time.monotonic() if timestamp is None else timestamp
        if level == "NORMAL":
            self.active.clear()
            return None
        key = f"{level}:{reason}"
        previous = self.last_alert_at.get(key)
        if previous is not None and now - previous < self.cooldown_seconds:
            return self.active.get(key)
        event = {
            "event_type": "DROWSINESS_ALERT",
            "severity": level,
            "reason": reason,
            "timestamp": now,
            "status": "ACTIVE",
        }
        self.last_alert_at[key] = now
        self.active[key] = event
        return event
