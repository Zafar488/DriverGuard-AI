from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class IntelligenceSnapshot:
    timestamp: datetime
    eye_state: str | None
    eye_closure_seconds: float
    blink_count: int
    blink_rate_per_minute: float
    last_blink_duration: float | None
    perclos: float | None
    perclos_coverage: float
    drowsiness_probability: float | None
    yawn_present: bool
    yawn_duration_seconds: float
    yawn_count: int
    risk_score: float
    risk_level: str
    indicators: tuple[str, ...] = field(default_factory=tuple)
    alert: dict[str, Any] | None = None
    head_yaw: float | None = None
    head_pitch: float | None = None
    head_roll: float | None = None
    attention_duration_seconds: float = 0.0
