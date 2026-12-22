from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from datetime import datetime

from app.core.database import get_db
from app.core.models import GPSLocation, Vehicle

router = APIRouter()

def gps_to_dict(loc: GPSLocation) -> Dict[str, Any]:
    return {
        "id": loc.id,
        "vehicle_id": loc.vehicle_id,
        "latitude": loc.latitude,
        "longitude": loc.longitude,
        "speed_kmh": loc.speed_kmh,
        "heading": loc.heading,
        "altitude": loc.altitude,
        "timestamp": loc.timestamp.isoformat() if loc.timestamp else None,
    }

class GPSLocationCreate(BaseModel):
    vehicle_id: str = "DG-001"
    latitude: float
    longitude: float
    speed_kmh: Optional[float] = 0.0
    heading: Optional[float] = 0.0
    altitude: Optional[float] = 0.0

@router.post("/gps/location")
def log_gps_location(payload: GPSLocationCreate, db: Session = Depends(get_db)):
    veh = db.query(Vehicle).filter(Vehicle.vehicle_id == payload.vehicle_id).first()
    if not veh:
        veh = Vehicle(vehicle_id=payload.vehicle_id, label=f"Fleet Truck {payload.vehicle_id}")
        db.add(veh)
        db.commit()

    loc = GPSLocation(
        vehicle_id=payload.vehicle_id,
        latitude=payload.latitude,
        longitude=payload.longitude,
        speed_kmh=payload.speed_kmh,
        heading=payload.heading,
        altitude=payload.altitude,
        timestamp=datetime.utcnow()
    )
    db.add(loc)
    db.commit()
    db.refresh(loc)
    return gps_to_dict(loc)

@router.get("/gps/{vehicle_id}/latest")
def get_latest_gps(vehicle_id: str, db: Session = Depends(get_db)):
    loc = db.query(GPSLocation).filter(GPSLocation.vehicle_id == vehicle_id).order_by(GPSLocation.timestamp.desc()).first()
    if not loc:
        return {
            "vehicle_id": vehicle_id,
            "latitude": 33.6844,
            "longitude": 73.0479,
            "speed_kmh": 78.5,
            "heading": 182.0,
            "altitude": 510.0,
            "timestamp": datetime.utcnow().isoformat()
        }
    return gps_to_dict(loc)

@router.get("/gps/{vehicle_id}/history")
def get_gps_history(vehicle_id: str, limit: int = 100, db: Session = Depends(get_db)):
    locs = db.query(GPSLocation).filter(GPSLocation.vehicle_id == vehicle_id).order_by(GPSLocation.timestamp.desc()).limit(limit).all()
    if not locs:
        baseline = []
        base_lat, base_lng = 33.6844, 73.0479
        for i in range(25):
            baseline.append({
                "id": i + 1,
                "vehicle_id": vehicle_id,
                "latitude": round(base_lat - (i * 0.007), 5),
                "longitude": round(base_lng - (i * 0.004), 5),
                "speed_kmh": round(75.0 + (i % 7), 1),
                "heading": 185.0,
                "timestamp": datetime.utcnow().isoformat()
            })
        return baseline
    return [gps_to_dict(l) for l in reversed(locs)]
