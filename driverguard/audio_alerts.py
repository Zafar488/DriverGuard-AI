from __future__ import annotations

import base64
import threading
import time
from collections.abc import Callable


class AudioAlertManager:
    def __init__(self, cooldown_seconds: float = 4.0, beep: Callable[[], None] | None = None) -> None:
        self.cooldown_seconds = cooldown_seconds
        self._last_trigger = float("-inf")
        self._lock = threading.Lock()
        self._beep = beep or self._system_beep

    def trigger(self, reason: str, now: float | None = None) -> bool:
        current = time.monotonic() if now is None else now
        with self._lock:
            if current - self._last_trigger < self.cooldown_seconds:
                return False
            self._last_trigger = current
        threading.Thread(target=self._beep, name=f"driveguard-audio-{reason}", daemon=True).start()
        return True

    @staticmethod
    def _system_beep() -> None:
        try:
            import winsound

            winsound.Beep(1100, 250)
        except (ImportError, RuntimeError, OSError):
            return


def browser_alert_html(message: str = "Wake up! Please look straight at the road.") -> str:
    encoded = base64.b64encode(message.encode("utf-8")).decode("ascii")
    return f"""<script>
const text = atob("{encoded}");
const Ctx = window.AudioContext || window.webkitAudioContext;
if (Ctx) {{
  const ctx = new Ctx(), oscillator = ctx.createOscillator(), gain = ctx.createGain();
  oscillator.frequency.value = 880; gain.gain.value = 0.12;
  oscillator.connect(gain); gain.connect(ctx.destination);
  oscillator.start(); oscillator.stop(ctx.currentTime + 0.25);
}}
if ("speechSynthesis" in window) window.speechSynthesis.speak(new SpeechSynthesisUtterance(text));
</script>"""
