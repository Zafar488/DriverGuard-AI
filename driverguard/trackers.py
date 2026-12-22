from __future__ import annotations

from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class EyeUpdate:
    state: str | None
    closure_seconds: float
    closure_completed: bool
    closure_duration: float | None


class EyeTracker:
    def __init__(self, prolonged_seconds: float = 1.5) -> None:
        self.prolonged_seconds = prolonged_seconds
        self.closed_at: float | None = None
        self.last_state: str | None = None

    def update(self, state: str | None, timestamp: float) -> EyeUpdate:
        state = state if state in {"Open Eye", "Closed Eye"} else None
        completed = False
        duration = None
        if state == "Closed Eye" and self.closed_at is None:
            self.closed_at = timestamp
        elif state == "Open Eye" and self.closed_at is not None:
            duration = max(0.0, timestamp - self.closed_at)
            completed = True
            self.closed_at = None
        self.last_state = state
        current = max(0.0, timestamp - self.closed_at) if self.closed_at is not None else 0.0
        return EyeUpdate(state, current, completed, duration)


class BlinkTracker:
    def __init__(self, window_seconds: float = 60.0, min_seconds: float = 0.05, max_seconds: float = 1.0) -> None:
        self.window_seconds = window_seconds
        self.min_seconds = min_seconds
        self.max_seconds = max_seconds
        self.closed_at: float | None = None
        self.blinks: deque[float] = deque()
        self.last_duration: float | None = None

    def update(self, state: str | None, timestamp: float) -> None:
        if state == "Closed Eye" and self.closed_at is None:
            self.closed_at = timestamp
        elif state == "Open Eye" and self.closed_at is not None:
            duration = max(0.0, timestamp - self.closed_at)
            self.closed_at = None
            if self.min_seconds <= duration <= self.max_seconds:
                self.blinks.append(timestamp)
                self.last_duration = duration
        cutoff = timestamp - self.window_seconds
        while self.blinks and self.blinks[0] < cutoff:
            self.blinks.popleft()

    @property
    def count(self) -> int:
        return len(self.blinks)

    def rate_per_minute(self) -> float:
        return len(self.blinks) * 60.0 / self.window_seconds


class PerclosTracker:
    """Binary-classifier PERCLOS-like estimate over valid observed time."""

    def __init__(self, window_seconds: float = 60.0) -> None:
        self.window_seconds = window_seconds
        self.observations: deque[tuple[float, str]] = deque()

    def update(self, state: str | None, timestamp: float) -> tuple[float | None, float]:
        self.observations.append((timestamp, state if state in {"Open Eye", "Closed Eye"} else "Invalid"))
        cutoff = timestamp - self.window_seconds
        while self.observations and self.observations[0][0] < cutoff:
            self.observations.popleft()
        if len(self.observations) < 2:
            return None, 0.0
        closed = 0.0
        valid = 0.0
        for (start, state), (end, next_state) in zip(self.observations, list(self.observations)[1:]):
            duration = max(0.0, end - start)
            if state not in {"Open Eye", "Closed Eye"} or next_state not in {"Open Eye", "Closed Eye"}:
                continue
            valid += duration
            if state == "Closed Eye":
                closed += duration
        return (closed / valid if valid else None), min(1.0, valid / self.window_seconds)


class YawnTracker:
    def __init__(self, minimum_seconds: float = 2.0) -> None:
        self.minimum_seconds = minimum_seconds
        self.started_at: float | None = None
        self.completed_count = 0
        self.last_duration = 0.0

    def update(self, present: bool, timestamp: float, confidence: float = 0.0) -> dict[str, float | bool]:
        if present and self.started_at is None:
            self.started_at = timestamp
        if not present and self.started_at is not None:
            duration = max(0.0, timestamp - self.started_at)
            if duration >= self.minimum_seconds:
                self.completed_count += 1
                self.last_duration = duration
            self.started_at = None
        duration = max(0.0, timestamp - self.started_at) if self.started_at is not None else 0.0
        return {
            "present": present,
            "duration": duration,
            "completed_count": self.completed_count,
            "confidence": confidence,
            "confirmed": duration >= self.minimum_seconds,
        }


class AttentionTracker:
    def __init__(self, yaw_threshold: float = 25.0, pitch_threshold: float = 20.0, minimum_seconds: float = 2.5) -> None:
        self.yaw_threshold = yaw_threshold
        self.pitch_threshold = pitch_threshold
        self.minimum_seconds = minimum_seconds
        self.started_at: float | None = None

    def update(self, yaw: float | None, pitch: float | None, timestamp: float) -> dict[str, float | bool]:
        away = yaw is not None and pitch is not None and (
            abs(yaw) > self.yaw_threshold or abs(pitch) > self.pitch_threshold
        )
        if away and self.started_at is None:
            self.started_at = timestamp
        if not away:
            self.started_at = None
        duration = max(0.0, timestamp - self.started_at) if self.started_at is not None else 0.0
        return {"away": away, "duration": duration, "confirmed": duration >= self.minimum_seconds}


class DrowsinessStateTracker:
    """Tracks continuous states and state events over monotonic timestamps."""

    def __init__(self, rolling_seconds: float = 8.0, fatigue_window_seconds: float = 15.0) -> None:
        self.rolling_seconds = rolling_seconds
        self.fatigue_window_seconds = fatigue_window_seconds
        self.state: str | None = None
        self.started_at: float | None = None
        self.drowsy_events: deque[float] = deque()
        self.fatigue_events: deque[float] = deque()

    def update(self, state: str | None, timestamp: float) -> dict[str, float | int | bool | str | None]:
        state = state if state in {"Awake", "Drowsy", "Fatigue"} else None
        if state != self.state:
            self.started_at = timestamp if state is not None else None
            if state == "Drowsy":
                self.drowsy_events.append(timestamp)
            elif state == "Fatigue":
                self.fatigue_events.append(timestamp)
        self.state = state
        while self.drowsy_events and self.drowsy_events[0] < timestamp - self.rolling_seconds:
            self.drowsy_events.popleft()
        while self.fatigue_events and self.fatigue_events[0] < timestamp - self.fatigue_window_seconds:
            self.fatigue_events.popleft()
        duration = max(0.0, timestamp - self.started_at) if self.started_at is not None else 0.0
        return {
            "state": state,
            "duration": duration,
            "drowsy_count": len(self.drowsy_events),
            "fatigue_count": len(self.fatigue_events),
            "continuous_drowsy": state == "Drowsy" and duration > 3.0,
            "rapid_microsleep": len(self.drowsy_events) >= 3,
            "fatigue_escalation": len(self.fatigue_events) >= 2,
        }


class RecklessDrivingTracker:
    def __init__(self, minimum_seconds: float = 1.5, minimum_samples: int = 3) -> None:
        self.minimum_seconds = minimum_seconds
        self.minimum_samples = minimum_samples
        self.started_at: float | None = None
        self.samples = 0

    def update(self, detected: bool, timestamp: float) -> dict[str, float | int | bool]:
        if detected:
            if self.started_at is None:
                self.started_at = timestamp
                self.samples = 0
            self.samples += 1
        else:
            self.started_at = None
            self.samples = 0
        duration = max(0.0, timestamp - self.started_at) if self.started_at is not None else 0.0
        return {
            "detected": detected,
            "duration": duration,
            "samples": self.samples,
            "confirmed": detected and (
                duration >= self.minimum_seconds or self.samples >= self.minimum_samples
            ),
        }
