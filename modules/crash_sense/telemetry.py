from __future__ import annotations

from .schemas import Telemetry


def validate_telemetry(payload: dict) -> Telemetry:
    return Telemetry.model_validate(payload)
