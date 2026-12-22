from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Iterator

from .schemas import Location


def simulate_route(
    vehicle_id: str = "DG-001",
    start_latitude: float = 33.6844,
    start_longitude: float = 73.0479,
    count: int = 20,
    step: float = 0.001,
    seed: int | None = None,
) -> Iterator[Location]:
    if count < 1:
        raise ValueError("count must be positive")
    timestamp = datetime.now(timezone.utc)
    for index in range(count):
        yield Location(
            vehicle_id=vehicle_id,
            latitude=start_latitude + index * step,
            longitude=start_longitude + index * step,
            timestamp=timestamp + timedelta(seconds=index),
            speed_kmh=35.0,
            heading_degrees=45.0,
            source="SIMULATED",
        )
