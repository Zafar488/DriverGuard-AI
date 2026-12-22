from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Location(BaseModel):
    model_config = ConfigDict(extra="forbid")
    vehicle_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9._-]+$")
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    timestamp: datetime
    accuracy_meters: float | None = Field(default=None, ge=0, le=10000)
    speed_kmh: float | None = Field(default=None, ge=0, le=500)
    heading_degrees: float | None = Field(default=None, ge=0, le=360)
    source: str = Field(default="SIMULATED", min_length=1, max_length=32)

    @field_validator("timestamp")
    @classmethod
    def aware_timestamp(cls, value: datetime) -> datetime:
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


class IncidentStatus(StrEnum):
    OPEN = "OPEN"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    INVESTIGATING = "INVESTIGATING"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


class IncidentCreate(BaseModel):
    incident_id: str = Field(default_factory=lambda: str(uuid4()))
    vehicle_id: str = Field(min_length=1, max_length=64)
    event_id: str | None = None
    severity: str = Field(min_length=1, max_length=16)
    description: str = Field(min_length=1, max_length=500)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    created_at: datetime
    status: IncidentStatus = IncidentStatus.OPEN
    blackbox_path: str | None = Field(default=None, max_length=256)


class IncidentUpdate(BaseModel):
    status: IncidentStatus | None = None
    note: str | None = Field(default=None, max_length=1000)
    blackbox_path: str | None = Field(default=None, max_length=256)


class GeofenceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    center_latitude: float = Field(ge=-90, le=90)
    center_longitude: float = Field(ge=-180, le=180)
    radius_meters: float = Field(gt=0, le=1_000_000)
    enabled: bool = True


class SyncItem(BaseModel):
    event_id: str = Field(min_length=1, max_length=64)
    payload: dict


class NotificationRequest(BaseModel):
    subject: str = Field(min_length=1, max_length=255)
    body: str = Field(min_length=1, max_length=10000)
    recipient: str = Field(min_length=3, max_length=320)
    event_id: str | None = Field(default=None, max_length=64)


class NotificationTestRequest(BaseModel):
    recipient: str = Field(min_length=3, max_length=320)
