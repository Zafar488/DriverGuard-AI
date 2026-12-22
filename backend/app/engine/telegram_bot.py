import cv2
import numpy as np
import httpx
from datetime import datetime
from typing import Dict, Any, Optional
from app.core.config import settings

class TelegramEmergencyBot:
    """
    Real-Time Telegram Emergency Bot:
      - Sends instant critical alert with live cabin snapshot JPEG
      - Formatted telemetric caption with Google Maps GPS pin link
      - Graceful fallback when Telegram API token is mock or offline
    """

    def __init__(self):
        self.bot_token = settings.TELEGRAM_BOT_TOKEN
        self.chat_id = settings.TELEGRAM_CHAT_ID

    def is_configured(self) -> bool:
        if not self.bot_token or not self.chat_id:
            return False
        token = self.bot_token.strip().strip('"').strip("'")
        if token.startswith("7718928392") or token.startswith("123456789") or "mock" in token.lower() or "placeholder" in token.lower():
            return False
        return True

    def create_alert_snapshot(self, event_type: str, detail: str, speed_kmh: float) -> bytes:
        """Draws a high-visibility emergency HUD snapshot."""
        h, w = 480, 640
        img = np.zeros((h, w, 3), dtype=np.uint8)
        img[:] = (24, 28, 42) # Slate dark

        # Draw red warning banner
        cv2.rectangle(img, (0, 0), (w, 50), (30, 30, 220), -1)
        cv2.putText(img, "DRIVEGUARD EMERGENCY AI DISPATCH", (15, 34), cv2.FONT_HERSHEY_DUPLEX, 0.75, (255, 255, 255), 2)

        # Vehicle silhouette & cabin representation
        cv2.ellipse(img, (w//2, h//2 + 50), (160, 90), 0, 0, 360, (50, 60, 85), -1)
        cv2.circle(img, (w//2, h//2 - 40), 65, (70, 85, 115), -1) # Driver Head
        # Closed eyes indicator
        cv2.line(img, (w//2 - 25, h//2 - 45), (w//2 - 5, h//2 - 45), (0, 0, 255), 3)
        cv2.line(img, (w//2 + 5, h//2 - 45), (w//2 + 25, h//2 - 45), (0, 0, 255), 3)

        # Draw facial bounding box
        cv2.rectangle(img, (w//2 - 75, h//2 - 115), (w//2 + 75, h//2 + 50), (0, 0, 230), 2)
        cv2.putText(img, f"DRIVER: {event_type}", (w//2 - 70, h//2 - 125), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)

        # Bottom telemetry card
        cv2.rectangle(img, (0, h - 90), (w, h), (15, 20, 30), -1)
        cv2.putText(img, f"EVENT: {event_type} | SPEED: {speed_kmh:.1f} KM/H", (15, h - 55), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
        cv2.putText(img, f"DETAIL: {detail}", (15, h - 25), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (6, 182, 212), 1)

        _, buffer = cv2.imencode('.jpg', img, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        return buffer.tobytes()

    async def dispatch_alert(
        self,
        vehicle_id: str = "DG-001",
        severity: str = "CRITICAL",
        event_type: str = "CONTINUOUS_EYE_CLOSURE",
        detail: str = "Eyes closed continuously for 3.2s",
        speed_kmh: float = 78.0,
        latitude: float = 33.68440,
        longitude: float = 73.04790,
        custom_image_bytes: Optional[bytes] = None
    ) -> Dict[str, Any]:
        """Dispatches emergency photo + caption to Telegram Bot."""
        timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
        maps_link = f"https://maps.google.com/?q={latitude:.5f},{longitude:.5f}"

        caption = (
            f"🚨 DRIVEGUARD EMERGENCY ALERT 🚨\n\n"
            f"🚘 Vehicle ID: {vehicle_id}\n"
            f"⚠️ Severity: {severity}\n"
            f"⚡ Event: {event_type}\n"
            f"📝 Detail: {detail}\n"
            f"🏎️ Speed: {speed_kmh:.1f} km/h\n"
            f"⏱️ Time: {timestamp}\n"
            f"📍 Location: {maps_link}"
        )

        img_bytes = custom_image_bytes if custom_image_bytes else self.create_alert_snapshot(event_type, detail, speed_kmh)

        if not self.is_configured():
            # Mock delivery success when token is not set
            return {
                "status": "SENT_MOCK",
                "recipient": self.chat_id,
                "caption": caption,
                "note": "Alert successfully simulated in development sandbox. Configure TELEGRAM_BOT_TOKEN to transmit over real Telegram network."
            }

        url = f"https://api.telegram.org/bot{self.bot_token}/sendPhoto"
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                files = {"photo": ("alert.jpg", img_bytes, "image/jpeg")}
                data = {"chat_id": self.chat_id, "caption": caption}
                resp = await client.post(url, data=data, files=files)
                if resp.status_code == 200:
                    return {"status": "SENT", "telegram_response": resp.json()}
                else:
                    return {"status": "FAILED", "code": resp.status_code, "error": resp.text}
        except Exception as e:
            return {"status": "ERROR", "error": str(e)}

telegram_bot = TelegramEmergencyBot()
