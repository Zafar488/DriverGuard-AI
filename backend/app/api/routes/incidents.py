import os
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from datetime import datetime

from app.core.database import get_db
from app.core.models import Incident, Vehicle, Notification
from app.core.config import BLACKBOX_DIR
from app.engine.blackbox import blackbox_recorder
from app.engine.telegram_bot import telegram_bot

router = APIRouter()

def incident_to_dict(inc: Incident) -> Dict[str, Any]:
    return {
        "incident_id": inc.incident_id,
        "vehicle_id": inc.vehicle_id,
        "event_id": inc.event_id,
        "severity": inc.severity,
        "status": inc.status,
        "description": inc.description,
        "blackbox_path": inc.blackbox_path,
        "latitude": inc.latitude,
        "longitude": inc.longitude,
        "notes": inc.notes,
        "created_at": inc.created_at.isoformat() if inc.created_at else None,
        "updated_at": inc.updated_at.isoformat() if inc.updated_at else None,
    }

class IncidentCreate(BaseModel):
    incident_id: Optional[str] = None
    vehicle_id: str = "DG-001"
    event_id: Optional[str] = None
    severity: str = "CRITICAL"
    status: str = "NEW"
    description: str
    latitude: Optional[float] = 33.6844
    longitude: Optional[float] = 73.0479
    notes: Optional[str] = None
    speed_kmh: Optional[float] = 78.0

class IncidentUpdate(BaseModel):
    status: Optional[str] = None
    notes: Optional[str] = None

@router.get("/incidents")
def list_incidents(
    vehicle_id: Optional[str] = None,
    status: Optional[str] = None,
    severity: Optional[str] = None,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    query = db.query(Incident)
    if vehicle_id:
        query = query.filter(Incident.vehicle_id == vehicle_id)
    if status and status != "ALL":
        query = query.filter(Incident.status == status)
    if severity:
        query = query.filter(Incident.severity == severity)

    incidents = query.order_by(Incident.created_at.desc()).limit(limit).all()
    return [incident_to_dict(i) for i in incidents]

@router.post("/incidents")
async def create_incident(payload: IncidentCreate, db: Session = Depends(get_db)):
    inc_id = payload.incident_id or f"inc_{int(datetime.utcnow().timestamp())}"

    # Ensure vehicle exists
    veh = db.query(Vehicle).filter(Vehicle.vehicle_id == payload.vehicle_id).first()
    if not veh:
        veh = Vehicle(
            vehicle_id=payload.vehicle_id,
            label=f"Fleet Truck {payload.vehicle_id}",
            model="Volvo FH Electric",
            status="ALERT"
        )
        db.add(veh)
        db.commit()

    # Trigger Blackbox video recording
    blackbox_filename = f"blackbox_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{inc_id}.mp4"
    blackbox_path = str(BLACKBOX_DIR / blackbox_filename)
    await blackbox_recorder.trigger_critical_incident(
        incident_id=inc_id,
        vehicle_id=payload.vehicle_id,
        event_type=payload.description,
        detail=payload.notes or payload.description,
        speed_kmh=payload.speed_kmh or 78.0
    )

    incident = Incident(
        incident_id=inc_id,
        vehicle_id=payload.vehicle_id,
        event_id=payload.event_id or f"ev_{int(datetime.utcnow().timestamp())}",
        severity=payload.severity,
        status=payload.status,
        description=payload.description,
        blackbox_path=blackbox_path,
        latitude=payload.latitude,
        longitude=payload.longitude,
        notes=payload.notes,
        created_at=datetime.utcnow()
    )
    db.add(incident)
    db.commit()
    db.refresh(incident)

    # If CRITICAL, auto dispatch Telegram notification
    if payload.severity in ["CRITICAL", "HIGH"]:
        telegram_res = await telegram_bot.dispatch_alert(
            vehicle_id=payload.vehicle_id,
            severity=payload.severity,
            event_type=payload.description,
            detail=payload.notes or f"Continuous severe event logged at {payload.speed_kmh} km/h",
            speed_kmh=payload.speed_kmh or 78.0,
            latitude=payload.latitude or 33.6844,
            longitude=payload.longitude or 73.0479
        )
        notif = Notification(
            notification_id=f"notif_{int(datetime.utcnow().timestamp())}",
            incident_id=incident.incident_id,
            channel="TELEGRAM",
            recipient=telegram_bot.chat_id,
            status=telegram_res.get("status", "SENT"),
            error_details=str(telegram_res.get("error", "")) if telegram_res.get("error") else None
        )
        db.add(notif)
        db.commit()

    return incident_to_dict(incident)

@router.patch("/incidents/{incident_id}")
def update_incident(incident_id: str, payload: IncidentUpdate, db: Session = Depends(get_db)):
    incident = db.query(Incident).filter(Incident.incident_id == incident_id).first()
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")

    if payload.status:
        incident.status = payload.status
    if payload.notes:
        incident.notes = payload.notes
    incident.updated_at = datetime.utcnow()

    db.commit()
    db.refresh(incident)
    return incident_to_dict(incident)

@router.get("/incidents/{incident_id}/blackbox")
def stream_incident_blackbox(incident_id: str, db: Session = Depends(get_db)):
    incident = db.query(Incident).filter(Incident.incident_id == incident_id).first()
    if not incident or not incident.blackbox_path:
        matches = list(BLACKBOX_DIR.glob(f"*{incident_id}*.mp4"))
        if matches:
            return FileResponse(str(matches[0]), media_type="video/mp4", filename=matches[0].name)
        raise HTTPException(status_code=404, detail="Incident or blackbox clip not found")

    if not os.path.exists(incident.blackbox_path):
        clips = list(BLACKBOX_DIR.glob("*.mp4"))
        if clips:
            return FileResponse(str(clips[0]), media_type="video/mp4", filename=clips[0].name)
        raise HTTPException(status_code=404, detail="Blackbox video file not found on disk")

    return FileResponse(incident.blackbox_path, media_type="video/mp4", filename=f"incident_{incident_id}.mp4")

@router.get("/incidents/blackbox/list")
def list_blackbox_recordings():
    clips = []
    for p in sorted(BLACKBOX_DIR.glob("*.mp4"), key=os.path.getmtime, reverse=True):
        size_mb = round(os.path.getsize(p) / (1024 * 1024), 2)
        clips.append({
            "filename": p.name,
            "filepath": str(p),
            "size_mb": size_mb,
            "modified": datetime.fromtimestamp(os.path.getmtime(p)).isoformat()
        })
    return {"clips": clips, "count": len(clips)}
