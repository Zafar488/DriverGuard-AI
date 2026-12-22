from __future__ import annotations

from dataclasses import dataclass

from .schemas import Telemetry


@dataclass(frozen=True)
class Anomaly:
    event_type: str
    description: str
    severity_hint: str


class AnomalyDetector:
    def __init__(
        self,
        acceleration_threshold: float = 4.0,
        deceleration_threshold: float = -4.0,
        speed_threshold: float = 130.0,
        interval_tolerance_seconds: float = 2.0,
    ) -> None:
        self.acceleration_threshold = acceleration_threshold
        self.deceleration_threshold = deceleration_threshold
        self.speed_threshold = speed_threshold
        self.interval_tolerance_seconds = interval_tolerance_seconds
        self.previous: Telemetry | None = None

    def detect(self, telemetry: Telemetry) -> list[Anomaly]:
        findings: list[Anomaly] = []
        if telemetry.acceleration_ms2 >= self.acceleration_threshold:
            findings.append(Anomaly("SUDDEN_ACCELERATION", "Acceleration exceeded configured threshold.", "HIGH"))
        if telemetry.acceleration_ms2 <= self.deceleration_threshold:
            findings.append(Anomaly("SUDDEN_DECELERATION", "Deceleration exceeded configured threshold.", "HIGH"))
        if telemetry.speed_kmh > self.speed_threshold:
            findings.append(Anomaly("ABNORMAL_SPEED", "Speed exceeded configured threshold.", "WARNING"))
        if self.previous is not None:
            interval = (telemetry.timestamp - self.previous.timestamp).total_seconds()
            if interval < 0 or interval > self.interval_tolerance_seconds:
                findings.append(Anomaly("TELEMETRY_ANOMALY", "Telemetry interval is irregular.", "WARNING"))
        self.previous = telemetry
        return findings
