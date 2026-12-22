import os
import cv2
import numpy as np
from datetime import datetime
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import settings, BLACKBOX_DIR, REPORTS_DIR
from app.core.database import engine, Base, SessionLocal
from app.core.models import Vehicle, Incident, Geofence, GPSLocation
from app.api.api import api_router
from app.api.routes.cockpit import ws_router as cockpit_ws_router

# Initialize database schema
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="DriveGuard-AI API",
    description="Edge-to-cloud commercial fleet intelligence system API.",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Routers
app.include_router(api_router, prefix="/api")
app.include_router(cockpit_ws_router) # WebSocket at /ws/cockpit

# Static files for blackbox video downloads
app.mount("/static/blackbox", StaticFiles(directory=str(BLACKBOX_DIR)), name="blackbox")

def seed_sample_database():
    """Seeds baseline fleet records, demo incidents, and creates an initial blackbox mp4 video."""
    db = SessionLocal()
    try:
        # 1. Sample Vehicle
        v = db.query(Vehicle).filter(Vehicle.vehicle_id == "DG-001").first()
        if not v:
            v = Vehicle(
                vehicle_id="DG-001",
                label="Fleet Alpha Heavy Hauler",
                model="Volvo FH Electric 2026",
                license_plate="ISB-9284",
                status="ACTIVE"
            )
            db.add(v)
            db.commit()

        # 2. Sample Blackbox Clip
        demo_clip_path = BLACKBOX_DIR / "blackbox_demo_incident.mp4"
        if not demo_clip_path.exists():
            h, w = 480, 640
            fps = 20
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            writer = cv2.VideoWriter(str(demo_clip_path), fourcc, fps, (w, h))
            for i in range(fps * 6): # 6 seconds sample clip
                frame = np.zeros((h, w, 3), dtype=np.uint8)
                frame[:] = (18, 22, 35) # Dark slate
                # Top watermark
                cv2.rectangle(frame, (0, 0), (w, 36), (15, 23, 42), -1)
                cv2.putText(frame, f"DRIVEGUARD BLACKBOX | DG-001 | FRAME {i+1}/120 | 82 KM/H", (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (6, 182, 212), 2)
                # Head silhouette
                cv2.circle(frame, (w//2, h//2 - 20), 70, (70, 85, 115), -1)
                # Red alert lower third
                if i > 40:
                    cv2.rectangle(frame, (0, h - 50), (w, h), (0, 0, 180), -1)
                    cv2.putText(frame, "INCIDENT TRIGGER: CONTINUOUS EYE CLOSURE (3.2s)", (15, h - 18), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (255, 255, 255), 2)
                writer.write(frame)
            writer.release()

        # 3. Sample Incident
        inc = db.query(Incident).filter(Incident.incident_id == "inc_demo_01").first()
        if not inc:
            inc = Incident(
                incident_id="inc_demo_01",
                vehicle_id="DG-001",
                event_id="ev_drowsy_01",
                severity="CRITICAL",
                status="NEW",
                description="CONTINUOUS_EYE_CLOSURE",
                blackbox_path=str(demo_clip_path),
                latitude=33.6844,
                longitude=73.0479,
                notes="Driver eyes remained closed for 3.2s on Motorway M-2. Telegram notification auto-dispatched."
            )
            db.add(inc)

            inc2 = Incident(
                incident_id="inc_demo_02",
                vehicle_id="DG-001",
                event_id="ev_brake_02",
                severity="HIGH",
                status="ACKNOWLEDGED",
                description="SUDDEN_DECELERATION",
                blackbox_path=str(demo_clip_path),
                latitude=33.5512,
                longitude=73.0118,
                notes="Emergency hard braking deceleration detected (-4.8 m/s²)."
            )
            db.add(inc2)
            db.commit()

        # 4. Geofence
        geo = db.query(Geofence).filter(Geofence.geofence_id == "geo_isb").first()
        if not geo:
            geo = Geofence(
                geofence_id="geo_isb",
                name="Islamabad Motorway Toll Plaza Gateway",
                vehicle_id="DG-001",
                fence_type="CIRCLE",
                coordinates_json={"lat": 33.6844, "lng": 73.0479, "radius_meters": 4000},
                active=True
            )
            db.add(geo)
            db.commit()

    except Exception as e:
        print(f"Error seeding DB: {e}")
    finally:
        db.close()

seed_sample_database()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
