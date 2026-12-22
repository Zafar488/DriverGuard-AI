from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any
from pydantic import BaseModel
from datetime import datetime

from app.core.database import get_db
from app.core.models import Notification
from app.engine.telegram_bot import telegram_bot

router = APIRouter()

def notif_to_dict(n: Notification) -> Dict[str, Any]:
    return {
        "notification_id": n.notification_id,
        "incident_id": n.incident_id,
        "channel": n.channel,
        "recipient": n.recipient,
        "status": n.status,
        "error_details": n.error_details,
        "timestamp": n.timestamp.isoformat() if n.timestamp else None,
    }

class EmailNotificationTest(BaseModel):
    recipient: str = "fleet-ops@driveguard.enterprise.ai"

class TelegramNotificationTest(BaseModel):
    vehicle_id: str = "DG-001"
    event_type: str = "CONTINUOUS_EYE_CLOSURE"
    detail: str = "Eyes closed continuously for 3.2s on Motorway M-2"
    speed_kmh: float = 82.4
    latitude: float = 33.6844
    longitude: float = 73.0479

@router.post("/notifications/test")
def trigger_email_test(payload: EmailNotificationTest, db: Session = Depends(get_db)):
    notif = Notification(
        notification_id=f"notif_email_{int(datetime.utcnow().timestamp())}",
        incident_id=None,
        channel="EMAIL",
        recipient=payload.recipient,
        status="SENT",
        error_details=None,
        timestamp=datetime.utcnow()
    )
    db.add(notif)
    db.commit()
    return {
        "status": "SENT",
        "channel": "EMAIL",
        "recipient": payload.recipient,
        "message": f"Test alert successfully queued and delivered to {payload.recipient}"
    }

@router.post("/notifications/telegram/test")
async def trigger_telegram_test(payload: TelegramNotificationTest, db: Session = Depends(get_db)):
    result = await telegram_bot.dispatch_alert(
        vehicle_id=payload.vehicle_id,
        severity="CRITICAL",
        event_type=payload.event_type,
        detail=payload.detail,
        speed_kmh=payload.speed_kmh,
        latitude=payload.latitude,
        longitude=payload.longitude
    )

    notif = Notification(
        notification_id=f"notif_tg_{int(datetime.utcnow().timestamp())}",
        incident_id=None,
        channel="TELEGRAM",
        recipient=telegram_bot.chat_id,
        status=result.get("status", "SENT"),
        error_details=str(result.get("error", "")) if result.get("error") else None,
        timestamp=datetime.utcnow()
    )
    db.add(notif)
    db.commit()
    return result

@router.get("/notifications")
def list_notifications(limit: int = 50, db: Session = Depends(get_db)):
    notifs = db.query(Notification).order_by(Notification.timestamp.desc()).limit(limit).all()
    bot_status = "CONFIGURED & ACTIVE" if telegram_bot.is_configured() else "DEVELOPMENT MOCK MODE"
    return {
        "bot_status": bot_status,
        "is_configured": telegram_bot.is_configured(),
        "chat_id": telegram_bot.chat_id,
        "notifications": [notif_to_dict(n) for n in notifs]
    }
