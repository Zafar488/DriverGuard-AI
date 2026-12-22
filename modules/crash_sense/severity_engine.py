from __future__ import annotations

from .schemas import CrashEvent, EventSeverity


def severity_for(event: CrashEvent) -> EventSeverity:
    if event.event_type in {"SUDDEN_ACCELERATION", "SUDDEN_DECELERATION"}:
        return EventSeverity.HIGH
    if event.event_type == "ABNORMAL_SPEED":
        return EventSeverity.WARNING
    return event.severity
