from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from typing import Iterator

from .schemas import Telemetry


def simulate(
    vehicle_id: str = "DG-001",
    scenario: str = "normal",
    count: int = 20,
    interval_seconds: float = 1.0,
    seed: int | None = None,
) -> Iterator[Telemetry]:
    if count < 1:
        raise ValueError("count must be positive")
    rng = random.Random(seed)
    timestamp = (
        datetime(2026, 1, 1, tzinfo=timezone.utc)
        if seed is not None
        else datetime.now(timezone.utc)
    )
    speed = 50.0
    for index in range(count):
        acceleration = rng.uniform(-0.2, 0.2)
        if scenario == "sudden_acceleration" and index == count // 2:
            acceleration = 5.0
        elif scenario == "sudden_deceleration" and index == count // 2:
            acceleration = -5.0
        elif scenario == "unusual_speed" and index >= count // 2:
            speed = 150.0
        elif scenario == "fluctuating":
            acceleration = 3.0 if index % 2 else -3.0
        elif scenario == "stationary":
            speed = 0.0
            acceleration = 0.0
        elif scenario == "missing" and index == count // 2:
            timestamp += timedelta(seconds=interval_seconds * 3)
        speed = max(0.0, speed + acceleration * interval_seconds)
        yield Telemetry(
            vehicle_id=vehicle_id,
            speed_kmh=speed,
            acceleration_ms2=acceleration,
            timestamp=timestamp,
            vehicle_status="SIMULATED",
        )
        timestamp += timedelta(seconds=interval_seconds)
