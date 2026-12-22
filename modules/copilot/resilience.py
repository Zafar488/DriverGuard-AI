from __future__ import annotations

import random
import threading
import time
from typing import Callable, Optional, Tuple
from .config import settings
from .prompts import OFFLINE_FAQ, STANDARD_REFUSALS
from .schemas import CopilotLanguage


class CircuitBreaker:
    """Thread-safe circuit breaker preventing cascade failures."""

    def __init__(self, failure_threshold: int = 3, reset_timeout_seconds: float = 30.0) -> None:
        self.failure_threshold = failure_threshold
        self.reset_timeout = reset_timeout_seconds
        self._consecutive_failures = 0
        self._last_failure_time = 0.0
        self._is_open = False
        self._lock = threading.Lock()

    def record_success(self) -> None:
        with self._lock:
            self._consecutive_failures = 0
            self._is_open = False

    def record_failure(self) -> None:
        with self._lock:
            self._consecutive_failures += 1
            self._last_failure_time = time.monotonic()
            if self._consecutive_failures >= self.failure_threshold:
                self._is_open = True

    def is_available(self) -> bool:
        with self._lock:
            if not self._is_open:
                return True
            # Check if reset timeout elapsed (Half-Open state)
            if time.monotonic() - self._last_failure_time >= self.reset_timeout:
                return True
            return False


CIRCUIT_BREAKER = CircuitBreaker()


def lookup_offline_faq(query: str, lang: CopilotLanguage) -> Optional[str]:
    """Matches query keywords against curated offline safety & operations FAQ."""
    q_lower = query.lower()
    for keywords, responses in OFFLINE_FAQ:
        if any(kw in q_lower for kw in keywords):
            return responses.get(lang.value, responses.get("en"))
    return None


def get_canned_fallback(lang: CopilotLanguage) -> str:
    """Ultimate safe fallback when all LLMs and offline FAQ fail."""
    fallbacks = {
        "en": "DriveGuard Copilot is temporarily offline. Drive safely and pull over if you feel tired or unsafe.",
        "ur": "ڈرائیو گارڈ کو-پائلٹ عارضی طور پر دستیاب نہیں ہے۔ احتیاط سے ڈرائیو کریں اور تھکن کی صورت میں گاڑی روک لیں۔",
        "roman_ur": "DriveGuard Copilot aarzi taur par offline hai. Ehtiyat se drive karein aur thakan ho to foran gaari rokein.",
    }
    return fallbacks.get(lang.value, fallbacks["en"])
