from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional, Any, Dict
from pydantic import BaseModel
from datetime import datetime

from app.core.database import get_db
from app.core.models import Geofence

router = APIRouter()

def geofence_to_dict(g: Geofence) -> Dict[str, Any]:
    return {
        "geofence_id": g.geofence_id,
        "name": g.name,
        "vehicle_id": g.vehicle_id,
        "fence_type": g.fence_type,
        "coordinates_json": g.coordinates_json,
        "active": g.active,
    }

class GeofenceCreate(BaseModel):
    geofence_id: Optional[str] = None
    name: str
    vehicle_id: Optional[str] = "DG-001"
    fence_type: str = "CIRCLE"
    coordinates_json: Dict[str, Any]
    active: bool = True

@router.get("/geofences")
def list_geofences(db: Session = Depends(get_db)):
    fences = db.query(Geofence).all()
    if not fences:
        default_fence = Geofence(
            geofence_id="geo_islamabad_hub",
            name="Islamabad Motorway Toll Plaza Hub",
            vehicle_id="DG-001",
            fence_type="CIRCLE",
            coordinates_json={"lat": 33.6844, "lng": 73.0479, "radius_meters": 3500},
            active=True
        )
        db.add(default_fence)
        db.commit()
        db.refresh(default_fence)
        return [geofence_to_dict(default_fence)]
    return [geofence_to_dict(f) for f in fences]

@router.post("/geofences")
def create_geofence(payload: GeofenceCreate, db: Session = Depends(get_db)):
    g_id = payload.geofence_id or f"geo_{int(datetime.utcnow().timestamp())}"
    fence = Geofence(
        geofence_id=g_id,
        name=payload.name,
        vehicle_id=payload.vehicle_id,
        fence_type=payload.fence_type,
        coordinates_json=payload.coordinates_json,
        active=payload.active
    )
    db.add(fence)
    db.commit()
    db.refresh(fence)
    return geofence_to_dict(fence)

@router.delete("/geofences/{geofence_id}")
def delete_geofence(geofence_id: str, db: Session = Depends(get_db)):
    fence = db.query(Geofence).filter(Geofence.geofence_id == geofence_id).first()
    if not fence:
        raise HTTPException(status_code=404, detail="Geofence not found")
    db.delete(fence)
    db.commit()
    return {"status": "DELETED", "geofence_id": geofence_id}
