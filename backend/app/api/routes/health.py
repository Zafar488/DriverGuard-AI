from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.core.database import get_db

router = APIRouter()

@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    db_status = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception as e:
        db_status = f"unhealthy: {str(e)}"

    return {
        "status": "ok",
        "service": "driveguard-backend",
        "database": db_status,
        "version": "1.0.0",
        "features": {
            "risk_fusion_engine": "active",
            "blackbox_circular_recorder": "active",
            "crashsense_telemetry": "active",
            "telegram_emergency_bot": "active",
            "pdf_report_generator": "active",
            "ai_voice_copilot": "active",
            "smart_poi_recommender": "active"
        }
    }
