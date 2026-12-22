from __future__ import annotations

import io
import json
import logging
import os
import threading
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from typing import Any

import cv2
import numpy as np

LOG = logging.getLogger("driveguard.telegram")


class TelegramEmergencyProvider:
    """Asynchronous Telegram bot notification dispatcher for visual cabin evidence & GPS pins."""

    def __init__(
        self,
        bot_token: str | None = None,
        chat_id: str | None = None,
        cooldown_seconds: float = 15.0,
    ) -> None:
        if bot_token is not None:
            self.bot_token = bot_token.strip("\"' ")
        else:
            self.bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip("\"' ")

        if chat_id is not None:
            self.chat_id = chat_id.strip("\"' ")
        else:
            self.chat_id = os.getenv("TELEGRAM_CHAT_ID", "").strip("\"' ")
        self.cooldown_seconds = cooldown_seconds
        self._last_sent_at = float("-inf")
        self._lock = threading.Lock()

    @property
    def is_configured(self) -> bool:
        return bool(self.bot_token and self.chat_id)

    def can_dispatch(self, now: float | None = None) -> bool:
        current = time.monotonic() if now is None else now
        with self._lock:
            if not self.is_configured:
                return False
            return (current - self._last_sent_at) >= self.cooldown_seconds

    def send_alert_async(
        self,
        vehicle_id: str,
        event_type: str,
        description: str,
        severity: str = "CRITICAL",
        frame: np.ndarray | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
        speed_kmh: float = 0.0,
        timestamp: datetime | None = None,
    ) -> bool:
        """Enqueue alert dispatch in a non-blocking daemon thread."""
        current = time.monotonic()
        with self._lock:
            if not self.is_configured:
                return False
            if current - self._last_sent_at < self.cooldown_seconds:
                return False
            self._last_sent_at = current

        frame_copy = frame.copy() if frame is not None else None
        threading.Thread(
            target=self.send_alert,
            args=(vehicle_id, event_type, description),
            kwargs={
                "severity": severity,
                "frame": frame_copy,
                "latitude": latitude,
                "longitude": longitude,
                "speed_kmh": speed_kmh,
                "timestamp": timestamp,
                "bypass_cooldown": True,
            },
            name="telegram-alert-dispatch",
            daemon=True,
        ).start()
        return True

    def send_alert(
        self,
        vehicle_id: str,
        event_type: str,
        description: str,
        severity: str = "CRITICAL",
        frame: np.ndarray | None = None,
        latitude: float | None = None,
        longitude: float | None = None,
        speed_kmh: float = 0.0,
        timestamp: datetime | None = None,
        bypass_cooldown: bool = False,
    ) -> dict[str, Any]:
        """Send visual photo alert or text alert to configured Telegram chat."""
        if not self.is_configured:
            LOG.info("Telegram emergency dispatch skipped: credentials unconfigured.")
            return {"status": "SKIPPED", "error": "unconfigured"}

        current = time.monotonic()
        if not bypass_cooldown:
            with self._lock:
                if current - self._last_sent_at < self.cooldown_seconds:
                    return {"status": "SKIPPED", "error": "cooldown_active"}
                self._last_sent_at = current

        dt = timestamp or datetime.now(timezone.utc)
        iso_time = dt.strftime("%Y-%m-%d %H:%M:%S UTC")

        loc_str = "Unavailable"
        if latitude is not None and longitude is not None:
            loc_str = f"https://maps.google.com/?q={latitude:.5f},{longitude:.5f}"

        caption = (
            f"🚨 DRIVEGUARD EMERGENCY ALERT 🚨\n\n"
            f"🚘 Vehicle ID: {vehicle_id}\n"
            f"⚠️ Severity: {severity}\n"
            f"⚡ Event: {event_type}\n"
            f"📝 Detail: {description}\n"
            f"🏎️ Speed: {speed_kmh:.0f} km/h\n"
            f"⏱️ Time: {iso_time}\n"
            f"📍 Location: {loc_str}"
        )

        try:
            if frame is not None and frame.size > 0:
                success, buffer = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
                if success:
                    return self._post_photo(buffer.tobytes(), caption)

            return self._post_message(caption)
        except Exception as exc:
            LOG.error("Telegram emergency dispatch failed: %s", exc)
            return {"status": "FAILED", "error": str(exc)}

    def _post_photo(self, photo_bytes: bytes, caption: str) -> dict[str, Any]:
        url = f"https://api.telegram.org/bot{self.bot_token}/sendPhoto"
        boundary = f"----WebKitFormBoundary{uuid.uuid4().hex}"
        body = io.BytesIO()

        # chat_id
        body.write(f"--{boundary}\r\n".encode("utf-8"))
        body.write(b'Content-Disposition: form-data; name="chat_id"\r\n\r\n')
        body.write(f"{self.chat_id}\r\n".encode("utf-8"))

        # caption
        body.write(f"--{boundary}\r\n".encode("utf-8"))
        body.write(b'Content-Disposition: form-data; name="caption"\r\n\r\n')
        body.write(f"{caption}\r\n".encode("utf-8"))

        # photo file
        body.write(f"--{boundary}\r\n".encode("utf-8"))
        body.write(b'Content-Disposition: form-data; name="photo"; filename="cabin_snapshot.jpg"\r\n')
        body.write(b"Content-Type: image/jpeg\r\n\r\n")
        body.write(photo_bytes)
        body.write(b"\r\n")

        body.write(f"--{boundary}--\r\n".encode("utf-8"))
        payload = body.getvalue()

        req = urllib.request.Request(
            url,
            data=payload,
            headers={
                "Content-Type": f"multipart/form-data; boundary={boundary}",
                "Content-Length": str(len(payload)),
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=6.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return {"status": "SENT", "response": data}

    def _post_message(self, text: str) -> dict[str, Any]:
        url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        payload = json.dumps({"chat_id": self.chat_id, "text": text}).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=6.0) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return {"status": "SENT", "response": data}


# Default singleton instance
TELEGRAM = TelegramEmergencyProvider()
