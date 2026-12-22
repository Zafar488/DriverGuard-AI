from __future__ import annotations

from datetime import datetime, timezone

from .anomaly_detector import Anomaly
from .schemas import CrashEvent, EventSeverity, Telemetry


def classify(telemetry: Telemetry, anomaly: Anomaly) -> CrashEvent:
    severity = EventSeverity(anomaly.severity_hint)
    return CrashEvent(
        vehicle_id=telemetry.vehicle_id,
        event_type=anomaly.event_type,
        severity=severity,
        description=anomaly.description,
        timestamp=telemetry.timestamp.astimezone(timezone.utc),
        metadata={
            "speed_kmh": telemetry.speed_kmh,
            "acceleration_ms2": telemetry.acceleration_ms2,
            "source": "CrashSense",
            "simulated": telemetry.vehicle_status == "SIMULATED",
        },
    )
