from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String, Text, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import settings, ROOT

logger = logging.getLogger("driveguard.copilot")
Base = declarative_base()


class CopilotAuditRecord(Base):
    __tablename__ = "copilot_audit"

    id = Column(Integer, primary_key=True, autoincrement=True)
    request_id = Column(String(64), index=True, nullable=False)
    session_hash = Column(String(64), index=True, nullable=False)
    language = Column(String(16), nullable=False)
    intent = Column(String(32), nullable=False)
    guard_decision = Column(String(32), nullable=False)
    refusal_flag = Column(Boolean, default=False)
    emergency_flag = Column(Boolean, default=False)
    model_used = Column(String(64), nullable=False)
    latency_total_ms = Column(Float, nullable=False)
    message_preview = Column(Text, nullable=True)
    timestamp = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), index=True)


# Initialize SQLite audit table safely
DB_PATH = ROOT / "driveguard.db"
engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
AuditSession = sessionmaker(bind=engine, autoflush=False)
try:
    Base.metadata.create_all(bind=engine)
except Exception as e:
    logger.warning("Could not auto-create copilot_audit table: %s", e)


class CopilotMetrics:
    """Thread-safe in-process metrics and rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.requests_total: int = 0
        self.refusals_total: int = 0
        self.emergencies_total: int = 0
        self.fallbacks_total: int = 0
        self.stt_failures_total: int = 0
        self.tts_failures_total: int = 0
        self._latencies: List[float] = []
        self._rate_limits: Dict[str, List[float]] = {}

    def record_request(
        self,
        request_id: str,
        session_id: str,
        language: str,
        intent: str,
        guard_decision: str,
        model_used: str,
        latency_total_ms: float,
        user_message: str,
        is_refusal: bool = False,
        is_emergency: bool = False,
    ) -> None:
        with self._lock:
            self.requests_total += 1
            if is_refusal:
                self.refusals_total += 1
            if is_emergency:
                self.emergencies_total += 1
            self._latencies.append(latency_total_ms)
            if len(self._latencies) > 1000:
                self._latencies = self._latencies[-1000:]

        session_hash = hashlib.sha256(session_id.encode("utf-8")).hexdigest()[:16]
        preview = user_message[:100] if settings.COPILOT_LOG_TEXT else "[REDACTED]"

        log_payload = {
            "event": "copilot_turn",
            "request_id": request_id,
            "session_hash": session_hash,
            "language": language,
            "intent": intent,
            "guard": guard_decision,
            "model": model_used,
            "latency_ms": round(latency_total_ms, 2),
            "refusal": is_refusal,
            "emergency": is_emergency,
        }
        logger.info(json.dumps(log_payload))

        # Async write to DB
        def _db_save():
            try:
                db = AuditSession()
                record = CopilotAuditRecord(
                    request_id=request_id,
                    session_hash=session_hash,
                    language=language,
                    intent=intent,
                    guard_decision=guard_decision,
                    refusal_flag=is_refusal,
                    emergency_flag=is_emergency,
                    model_used=model_used,
                    latency_total_ms=latency_total_ms,
                    message_preview=preview,
                )
                db.add(record)
                db.commit()
                db.close()
            except Exception as ex:
                logger.debug("Audit DB save skipped: %s", ex)

        threading.Thread(target=_db_save, daemon=True).start()

    def check_rate_limit(self, identifier: str, limit_per_minute: int = 20) -> bool:
        now = time.time()
        with self._lock:
            timestamps = self._rate_limits.setdefault(identifier, [])
            cutoff = now - 60.0
            timestamps = [t for t in timestamps if t >= cutoff]
            self._rate_limits[identifier] = timestamps
            if len(timestamps) >= limit_per_minute:
                return False  # Rate limit exceeded
            timestamps.append(now)
            return True

    def get_stats(self) -> dict:
        with self._lock:
            lats = sorted(self._latencies) if self._latencies else [0.0]
            p50 = lats[int(len(lats) * 0.50)]
            p95 = lats[int(len(lats) * 0.95)]
            return {
                "requests_total": self.requests_total,
                "refusals_total": self.refusals_total,
                "emergencies_total": self.emergencies_total,
                "fallbacks_total": self.fallbacks_total,
                "stt_failures_total": self.stt_failures_total,
                "tts_failures_total": self.tts_failures_total,
                "latency_p50_ms": round(p50, 1),
                "latency_p95_ms": round(p95, 1),
            }


METRICS = CopilotMetrics()
