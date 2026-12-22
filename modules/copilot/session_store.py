from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class ConversationTurn:
    role: str  # "user" | "assistant"
    content: str
    timestamp: float = field(default_factory=time.time)


@dataclass
class SessionData:
    session_id: str
    turns: List[ConversationTurn] = field(default_factory=list)
    created_at: float = field(default_factory=time.time)
    last_accessed_at: float = field(default_factory=time.time)
    last_response: Optional[dict] = None
    processed_request_ids: Dict[str, dict] = field(default_factory=dict)


class SessionStore:
    """Thread-safe, TTL-bounded, turn-limited conversation memory."""

    def __init__(self, ttl_seconds: float = 1800.0, max_turns: int = 6) -> None:
        self.ttl_seconds = ttl_seconds
        self.max_turns = max_turns  # 6 pairs = 12 messages
        self._sessions: Dict[str, SessionData] = {}
        self._lock = threading.Lock()

    def get_or_create(self, session_id: str) -> SessionData:
        now = time.time()
        with self._lock:
            self._cleanup_expired(now)
            session = self._sessions.get(session_id)
            if session is None:
                session = SessionData(session_id=session_id)
                self._sessions[session_id] = session
            session.last_accessed_at = now
            return session

    def add_turn(self, session_id: str, role: str, content: str) -> None:
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None:
                session = SessionData(session_id=session_id)
                self._sessions[session_id] = session
            session.turns.append(ConversationTurn(role=role, content=content))
            # Keep bounded history (last max_turns * 2 messages)
            max_msgs = self.max_turns * 2
            if len(session.turns) > max_msgs:
                session.turns = session.turns[-max_msgs:]
            session.last_accessed_at = time.time()

    def get_history(self, session_id: str) -> List[dict]:
        with self._lock:
            session = self._sessions.get(session_id)
            if not session:
                return []
            return [{"role": t.role, "content": t.content} for t in session.turns]

    def record_request(self, session_id: str, request_id: str, response_data: dict) -> None:
        with self._lock:
            session = self._sessions.get(session_id)
            if session:
                session.processed_request_ids[request_id] = response_data
                if len(session.processed_request_ids) > 50:
                    oldest = next(iter(session.processed_request_ids))
                    del session.processed_request_ids[oldest]

    def get_cached_response(self, session_id: str, request_id: str) -> Optional[dict]:
        with self._lock:
            session = self._sessions.get(session_id)
            if session:
                return session.processed_request_ids.get(request_id)
            return None

    def clear(self, session_id: str) -> bool:
        with self._lock:
            if session_id in self._sessions:
                del self._sessions[session_id]
                return True
            return False

    def _cleanup_expired(self, now: float) -> None:
        expired = [sid for sid, s in self._sessions.items() if now - s.last_accessed_at > self.ttl_seconds]
        for sid in expired:
            del self._sessions[sid]


SESSION_STORE = SessionStore()
