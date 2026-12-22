from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import uuid4
from pydantic import BaseModel, Field


class CopilotLanguage(str, Enum):
    EN = "en"
    UR = "ur"
    ROMAN_UR = "roman_ur"


class CopilotIntent(str, Enum):
    IN_SCOPE = "in_scope"
    REFUSAL = "refusal"
    EMERGENCY = "emergency"
    SMALLTALK_SAFE = "smalltalk_safe"


class GuardDecision(str, Enum):
    ALLOW = "ALLOW"
    EMERGENCY = "EMERGENCY"
    REFUSE = "REFUSE"
    SANITIZE = "SANITIZE"


class LatencyBreakdown(BaseModel):
    guard: float = 0.0
    llm: float = 0.0
    tts: float = 0.0
    total: float = 0.0


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=500)
    session_id: Optional[str] = Field(default_factory=lambda: str(uuid4()))
    voice_reply: bool = False
    client_lang_hint: Optional[str] = None
    stream: bool = False
    context: Optional[Dict[str, Any]] = None


class ChatResponse(BaseModel):
    reply: str
    language: CopilotLanguage
    audio_url: Optional[str] = None
    intent: CopilotIntent
    model_used: str
    latency_ms: LatencyBreakdown
    request_id: str = Field(default_factory=lambda: str(uuid4()))
    degraded: bool = False


class VoiceQueryResponse(BaseModel):
    transcript: str
    reply: str
    language: CopilotLanguage
    audio_url: Optional[str] = None
    intent: CopilotIntent
    model_used: str
    latency_ms: LatencyBreakdown
    request_id: str = Field(default_factory=lambda: str(uuid4()))
    degraded: bool = False


class TranscriptResult(BaseModel):
    text: str
    language: Optional[str] = None
    duration_s: float = 0.0
    confidence: Optional[float] = None


class AudioResult(BaseModel):
    audio_bytes: bytes
    file_id: str
    file_path: str
    duration_s: float = 0.0


class LiveContextSnapshot(BaseModel):
    driver_state: str = "alert"
    fatigue_score: float = 0.0
    risk_score: float = 0.0
    last_alerts: List[Dict[str, Any]] = Field(default_factory=list)
    seatbelt_on: bool = True
    phone_detected: bool = False
    duration_min: float = 0.0
    speed_kmh: float = 0.0
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class CopilotErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str


class CopilotErrorResponse(BaseModel):
    error: CopilotErrorDetail
