from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from .schemas import LiveContextSnapshot

# Global read-only registry updated non-blockingly by vision & telemetry engines
_LATEST_SNAPSHOT: Optional[LiveContextSnapshot] = None
_LAST_SNAPSHOT_TIME: float = 0.0


def publish_driveguard_snapshot(
    driver_state: str = "alert",
    fatigue_score: float = 0.0,
    risk_score: float = 0.0,
    last_alerts: Optional[List[Dict[str, Any]]] = None,
    seatbelt_on: bool = True,
    phone_detected: bool = False,
    duration_min: float = 0.0,
    speed_kmh: float = 0.0,
) -> None:
    """Non-blocking publisher called by background edge engines."""
    global _LATEST_SNAPSHOT, _LAST_SNAPSHOT_TIME
    _LATEST_SNAPSHOT = LiveContextSnapshot(
        driver_state=driver_state,
        fatigue_score=fatigue_score,
        risk_score=risk_score,
        last_alerts=last_alerts or [],
        seatbelt_on=seatbelt_on,
        phone_detected=phone_detected,
        duration_min=duration_min,
        speed_kmh=speed_kmh,
        timestamp=datetime.now(timezone.utc),
    )
    _LAST_SNAPSHOT_TIME = time.monotonic()


def get_latest_snapshot() -> Optional[LiveContextSnapshot]:
    """Thread-safe read-only snapshot retrieval."""
    return _LATEST_SNAPSHOT


class ContextBuilder:
    """Constructs grounded, injection-safe [LIVE_CONTEXT] prompt blocks."""

    @staticmethod
    def build_context_block(custom_context: Optional[Dict[str, Any]] = None) -> str:
        now = time.monotonic()
        snapshot = get_latest_snapshot()

        # If custom context passed from API request
        if custom_context:
            state = custom_context.get("driver_state", "alert")
            fatigue = custom_context.get("fatigue_score", 0.0)
            risk = custom_context.get("risk_score", 0.0)
            alerts = custom_context.get("last_alerts", [])
            seatbelt = "on" if custom_context.get("seatbelt_on", True) else "off"
            phone = "yes" if custom_context.get("phone_detected", False) else "no"
            duration = custom_context.get("duration_min", 0.0)
            speed = custom_context.get("speed_kmh", 75.0)
            freshness = "live"
        elif snapshot is not None and (now - _LAST_SNAPSHOT_TIME) <= 10.0:
            state = snapshot.driver_state
            fatigue = snapshot.fatigue_score
            risk = snapshot.risk_score
            alerts = snapshot.last_alerts[:5]
            seatbelt = "on" if snapshot.seatbelt_on else "off"
            phone = "yes" if snapshot.phone_detected else "no"
            duration = snapshot.duration_min
            speed = snapshot.speed_kmh
            freshness = f"{int(now - _LAST_SNAPSHOT_TIME)}s_ago"
        else:
            return (
                "\n[LIVE_CONTEXT]\n"
                "telemetry_status: NOT_AVAILABLE_OR_OFFLINE\n"
                "[/LIVE_CONTEXT]\n"
            )

        # Sanitize alerts string
        alert_strs = []
        for a in alerts:
            if isinstance(a, dict):
                a_type = str(a.get("type", "ALERT"))[:24]
                a_sec = a.get("seconds_ago", 0)
                alert_strs.append(f"({a_type}, {a_sec}s_ago)")
            else:
                alert_strs.append(str(a)[:24])

        alerts_formatted = ", ".join(alert_strs) if alert_strs else "none"

        return (
            f"\n[LIVE_CONTEXT]\n"
            f"telemetry_freshness: {freshness}\n"
            f"driver_state: {state} ; fatigue_score: {fatigue:.0f}/100 ; risk_score: {risk:.0f}/100\n"
            f"last_alerts: [{alerts_formatted}]\n"
            f"cabin: seatbelt={seatbelt}, phone_detected={phone}\n"
            f"trip: duration_min={duration:.1f}, speed_kmh={speed:.1f}\n"
            f"[/LIVE_CONTEXT]\n"
        )
