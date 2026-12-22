from datetime import datetime
from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime, Text, ForeignKey, JSON
from sqlalchemy.orm import relationship
from app.core.database import Base

class Vehicle(Base):
    __tablename__ = "vehicles"

    vehicle_id = Column(String(50), primary_key=True, index=True)
    label = Column(String(100), nullable=False)
    model = Column(String(100), default="Tesla Semi / Volvo FH")
    license_plate = Column(String(50), default="ISB-9284")
    status = Column(String(20), default="ACTIVE") # ACTIVE, INACTIVE, ALERT
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    gps_locations = relationship("GPSLocation", back_populates="vehicle", cascade="all, delete-orphan")
    incidents = relationship("Incident", back_populates="vehicle", cascade="all, delete-orphan")
    cabin_events = relationship("CabinEvent", back_populates="vehicle", cascade="all, delete-orphan")
    telemetry_readings = relationship("TelemetryReading", back_populates="vehicle", cascade="all, delete-orphan")
    geofences = relationship("Geofence", back_populates="vehicle", cascade="all, delete-orphan")


class GPSLocation(Base):
    __tablename__ = "gps_locations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    vehicle_id = Column(String(50), ForeignKey("vehicles.vehicle_id"), index=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    speed_kmh = Column(Float, default=0.0)
    heading = Column(Float, default=0.0)
    altitude = Column(Float, default=0.0)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)

    vehicle = relationship("Vehicle", back_populates="gps_locations")


class Incident(Base):
    __tablename__ = "incidents"

    incident_id = Column(String(50), primary_key=True, index=True)
    vehicle_id = Column(String(50), ForeignKey("vehicles.vehicle_id"), index=True)
    event_id = Column(String(50), nullable=True)
    severity = Column(String(20), default="HIGH") # INFO, WARN, HIGH, CRITICAL
    status = Column(String(20), default="NEW") # NEW, ACKNOWLEDGED, IN_PROGRESS, RESOLVED, CLOSED
    description = Column(String(255), nullable=False)
    blackbox_path = Column(String(255), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    vehicle = relationship("Vehicle", back_populates="incidents")
    notifications = relationship("Notification", back_populates="incident", cascade="all, delete-orphan")


class CabinEvent(Base):
    __tablename__ = "cabin_events"

    event_id = Column(String(50), primary_key=True, index=True)
    vehicle_id = Column(String(50), ForeignKey("vehicles.vehicle_id"), index=True)
    event_type = Column(String(50), nullable=False) # DROWSY, YAWN, PHONE, SEATBELT, SMOKING, RECKLESS
    severity = Column(String(20), default="WARN")
    description = Column(String(255), nullable=True)
    metadata_json = Column(JSON, default=dict)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)

    vehicle = relationship("Vehicle", back_populates="cabin_events")


class TelemetryReading(Base):
    __tablename__ = "telemetry_readings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    vehicle_id = Column(String(50), ForeignKey("vehicles.vehicle_id"), index=True)
    speed_kmh = Column(Float, default=0.0)
    acceleration_ms2 = Column(Float, default=0.0)
    steering_angle = Column(Float, default=0.0)
    pattern_detected = Column(String(100), default="NORMAL")
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)

    vehicle = relationship("Vehicle", back_populates="telemetry_readings")


class Geofence(Base):
    __tablename__ = "geofences"

    geofence_id = Column(String(50), primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    vehicle_id = Column(String(50), ForeignKey("vehicles.vehicle_id"), nullable=True)
    fence_type = Column(String(20), default="CIRCLE") # CIRCLE, POLYGON
    coordinates_json = Column(JSON, nullable=False) # {'lat': ..., 'lng': ..., 'radius_meters': ...} or [{'lat': ..., 'lng': ...}, ...]
    active = Column(Boolean, default=True)

    vehicle = relationship("Vehicle", back_populates="geofences")


class Notification(Base):
    __tablename__ = "notifications"

    notification_id = Column(String(50), primary_key=True, index=True)
    incident_id = Column(String(50), ForeignKey("incidents.incident_id"), nullable=True)
    channel = Column(String(20), default="TELEGRAM") # EMAIL, TELEGRAM, SMS
    recipient = Column(String(100), nullable=False)
    status = Column(String(20), default="SENT") # SENT, FAILED, SKIPPED
    error_details = Column(String(255), nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)

    incident = relationship("Incident", back_populates="notifications")
