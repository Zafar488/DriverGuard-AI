from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .schemas import IntelligenceSnapshot
from .trackers import (
    AttentionTracker,
    BlinkTracker,
    DrowsinessStateTracker,
    EyeTracker,
    PerclosTracker,
    YawnTracker,
    RecklessDrivingTracker,
)


class RiskEngine:
    def __init__(self, config: dict[str, Any] | None = None) -> None:
        config = config or {}
        self.eye = EyeTracker(float(config.get("closure_threshold_seconds", 3.0)))
        self.blinks = BlinkTracker(float(config.get("blink_window_seconds", 8.0)))
        self.perclos = PerclosTracker(float(config.get("perclos_window_seconds", 60.0)))
        self.yawns = YawnTracker(float(config.get("yawn_minimum_seconds", 2.0)))
        self.attention = AttentionTracker(
            float(config.get("head_yaw_threshold_degrees", 25.0)),
            float(config.get("head_pitch_threshold_degrees", 20.0)),
            float(config.get("attention_minimum_seconds", 2.5)),
        )
        self.drowsiness = DrowsinessStateTracker()
        self.reckless = RecklessDrivingTracker()
        self.perclos_high_started_at: float | None = None
        self.yawn_events: list[float] = []

    def update(
        self,
        timestamp: float,
        eye_state: str | None,
        drowsiness_probability: float | None,
        yawn_present: bool,
        yawn_confidence: float = 0.0,
        face_visible: bool = True,
        head_pose: tuple[float, float, float] | None = None,
        drowsiness_state: str | None = None,
        reckless_detected: bool = False,
    ) -> IntelligenceSnapshot:
        eye = self.eye.update(eye_state, timestamp)
        self.blinks.update(eye_state, timestamp)
        perclos, coverage = self.perclos.update(eye_state if face_visible else None, timestamp)
        yawn = self.yawns.update(yawn_present, timestamp, yawn_confidence)
        if yawn["completed_count"] > len(self.yawn_events):
            self.yawn_events.append(timestamp)
        self.yawn_events = [value for value in self.yawn_events if timestamp - value <= 60.0]
        pose = head_pose or (None, None, None)
        attention = self.attention.update(pose[0], pose[1], timestamp)
        drowsiness = self.drowsiness.update(drowsiness_state, timestamp)
        reckless = self.reckless.update(reckless_detected, timestamp)
        indicators: list[str] = []
        score = 0.0
        if bool(reckless["confirmed"]):
            score += 60
            indicators.append("RECKLESS_DRIVING")
        if bool(drowsiness["continuous_drowsy"]):
            score += 80
            indicators.append("CONTINUOUS_DROWSINESS")
        if bool(drowsiness["rapid_microsleep"]):
            score += 35
            indicators.append("RAPID_MICROSLEEP")
        if bool(drowsiness["fatigue_escalation"]):
            score += 40
            indicators.append("FATIGUE_ESCALATION")
        if eye.closure_seconds > 3.0:
            score += 80
            indicators.append("CRITICAL_EYE_CLOSURE")
        if len([value for value in self.blinks.blinks if timestamp - value <= 8.0]) >= 3:
            score += 35
            indicators.append("RAPID_MICROSLEEP")
            indicators.append("FREQUENT_EYE_CLOSURE")
        if perclos is not None and perclos >= 0.25:
            score += 25
            indicators.append("HIGH_PERCLOS_LIKE")
        if drowsiness_probability is not None and drowsiness_probability >= 0.31:
            score += 25
            indicators.append("DROWSINESS_MODEL_POSITIVE")
        if bool(yawn["confirmed"]):
            score += 20
            indicators.append("CONFIRMED_YAWN")
        if len(self.yawn_events) >= 2:
            score += 20
            indicators.append("CONSECUTIVE_YAWNS")
        if perclos is not None and perclos > 0.40:
            if self.perclos_high_started_at is None:
                self.perclos_high_started_at = timestamp
            if timestamp - self.perclos_high_started_at >= 5.0:
                score += 25
                indicators.append("SUSTAINED_HIGH_PERCLOS")
        else:
            self.perclos_high_started_at = None
        if bool(attention["confirmed"]):
            score += 20
            indicators.append("ATTENTION_WARNING")
        score = min(100.0, score)
        level = "CRITICAL" if score >= 70 or eye.closure_seconds > 3.0 or bool(drowsiness["continuous_drowsy"]) else "WARNING" if score >= 35 else "NORMAL"
        alert = None
        if bool(reckless["confirmed"]):
            alert = {"message": "Warning! Reckless driving behavior detected", "audio": True}
        elif bool(drowsiness["continuous_drowsy"]):
            alert = {"message": "Uth jayein! Aapko neend aa rahi hai", "audio": True}
        elif eye.closure_seconds > 3.0:
            alert = {"message": "Uth jayein! Drowsiness detected", "audio": True}
        elif len([value for value in self.blinks.blinks if timestamp - value <= 8.0]) >= 3:
            alert = {"message": "Rapid microsleep detected", "audio": True}
        elif bool(attention["confirmed"]):
            alert = {"message": "Samne dekhein! Gari ke samne tawajuh dein.", "audio": True}
        return IntelligenceSnapshot(
            timestamp=datetime.now(timezone.utc),
            eye_state=eye_state,
            eye_closure_seconds=eye.closure_seconds,
            blink_count=self.blinks.count,
            blink_rate_per_minute=self.blinks.rate_per_minute(),
            last_blink_duration=self.blinks.last_duration,
            perclos=perclos,
            perclos_coverage=coverage,
            drowsiness_probability=drowsiness_probability,
            yawn_present=bool(yawn["present"]),
            yawn_duration_seconds=float(yawn["duration"]),
            yawn_count=int(yawn["completed_count"]),
            risk_score=score,
            risk_level=level,
            indicators=tuple(indicators),
            alert=alert,
            head_yaw=pose[0],
            head_pitch=pose[1],
            head_roll=pose[2],
            attention_duration_seconds=float(attention["duration"]),
        )
