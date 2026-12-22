from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EventSeverity(StrEnum):
    INFO = "INFO"
    WARNING = "WARNING"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class Telemetry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vehicle_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9._-]+$")
    speed_kmh: float = Field(ge=0, le=500)
    acceleration_ms2: float = Field(ge=-100, le=100)
    timestamp: datetime
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    vehicle_status: str | None = Field(default=None, max_length=64)

    model_config = ConfigDict(extra="forbid", from_attributes=True)

    @field_validator("timestamp")
    @classmethod
    def timestamp_must_be_timezone_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value


class VehicleCreate(BaseModel):
    vehicle_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9._-]+$")
    registration_number: str | None = Field(default=None, max_length=32)
    vehicle_type: str | None = Field(default=None, max_length=64)
    status: str = Field(default="ACTIVE", max_length=32)


class VehicleRead(VehicleCreate):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class CrashEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    vehicle_id: str = Field(min_length=1, max_length=64)
    event_type: str = Field(min_length=1, max_length=64)
    severity: EventSeverity
    description: str = Field(min_length=1, max_length=500)
    timestamp: datetime
    metadata: dict = Field(default_factory=dict)
    status: str = Field(default="NEW", max_length=32)

    @field_validator("timestamp")
    @classmethod
    def normalize_timestamp(cls, value: datetime) -> datetime:
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
