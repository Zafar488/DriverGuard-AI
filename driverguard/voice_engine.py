from __future__ import annotations

import base64
import logging
import threading
import time
from pathlib import Path
from typing import Any

LOG = logging.getLogger("driveguard.voice")


CATEGORY_FILES = {
    "DROWSY": "alert_drowsy.wav",
    "GAZE": "alert_gaze.wav",
    "SEATBELT": "alert_seatbelt.wav",
    "PHONE": "alert_phone.wav",
    "RECKLESS": "alert_reckless.wav",
}

CATEGORY_PHRASES = {
    "DROWSY": "Wake up! Drowsiness detected. Hoshiyar ho jayen!",
    "GAZE": "Please focus on the road ahead. Samne dekhein!",
    "SEATBELT": "Please fasten your seatbelt. Seatbelt bandhein!",
    "PHONE": "Distracted driving. Put your mobile phone away!",
    "RECKLESS": "Warning! Reckless driving behavior detected!",
}


class VoiceEngine:
    """Non-blocking, thread-safe spoken voice warning manager with per-category cooldown."""

    def __init__(
        self,
        assets_dir: str | Path | None = None,
        audio_dir: str | Path | None = None,
        cooldown_seconds: float = 5.0,
        muted: bool = False,
    ) -> None:
        target = audio_dir if audio_dir is not None else assets_dir
        if target is not None:
            self.assets_dir = Path(target)
        else:
            self.assets_dir = Path(__file__).resolve().parent.parent / "frontend" / "public" / "assets" / "audio"
        self.cooldown_seconds = cooldown_seconds
        self.muted = muted
        self._last_played: dict[str, float] = {}
        self._lock = threading.Lock()

    @property
    def is_muted(self) -> bool:
        with self._lock:
            return self.muted

    @is_muted.setter
    def is_muted(self, value: bool) -> None:
        with self._lock:
            self.muted = bool(value)

    def toggle_mute(self) -> bool:
        with self._lock:
            self.muted = not self.muted
            return self.muted

    def classify_category(self, reason_or_event: str) -> str:
        text = str(reason_or_event).lower()
        if any(keyword in text for keyword in ("seatbelt", "belt", "unbuckled")):
            return "SEATBELT"
        if any(keyword in text for keyword in ("phone", "mobile", "cell")):
            return "PHONE"
        if any(keyword in text for keyword in ("reckless", "erratic", "dangerous")):
            return "RECKLESS"
        if any(keyword in text for keyword in ("gaze", "samne", "attention", "away", "focus", "pitch", "yaw")):
            return "GAZE"
        if any(keyword in text for keyword in ("drowsy", "sleep", "neend", "closure", "fatigue", "yawn", "microsleep", "wake")):
            return "DROWSY"
        return "DROWSY"

    def classify_alert(self, reason_or_event: str) -> str:
        """Map text or event name directly to target audio file name."""
        cat = self.classify_category(reason_or_event)
        return CATEGORY_FILES.get(cat, "alert_drowsy.wav")

    def play_alert(self, category_or_file: str, alert_text: str | None = None) -> bool:
        """Trigger voice playback by category name or audio file name."""
        del alert_text
        for cat, fname in CATEGORY_FILES.items():
            if category_or_file in (cat, fname):
                return self.trigger(cat)
        return self.trigger(category_or_file)

    def can_trigger(self, category: str, now: float | None = None) -> bool:
        current = time.monotonic() if now is None else now
        with self._lock:
            if self.muted:
                return False
            last = self._last_played.get(category, float("-inf"))
            return (current - last) >= self.cooldown_seconds

    def trigger(self, reason_or_category: str, now: float | None = None) -> bool:
        category = (
            reason_or_category
            if reason_or_category in CATEGORY_FILES
            else self.classify_category(reason_or_category)
        )
        current = time.monotonic() if now is None else now
        with self._lock:
            if self.muted:
                return False
            last = self._last_played.get(category, float("-inf"))
            if current - last < self.cooldown_seconds:
                return False
            self._last_played[category] = current

        threading.Thread(
            target=self._play_file,
            args=(category,),
            name=f"voice-alert-{category.lower()}",
            daemon=True,
        ).start()
        return True

    def _play_audio_file(self, audio_path: Path) -> None:
        if audio_path.exists():
            try:
                import winsound

                winsound.PlaySound(str(audio_path), winsound.SND_FILENAME | winsound.SND_ASYNC)
                return
            except Exception as exc:
                LOG.debug("winsound playback failed: %s; trying sounddevice", exc)
                try:
                    import sounddevice as sd
                    import wave

                    with wave.open(str(audio_path), "rb") as wf:
                        data = wf.readframes(wf.getnframes())
                        samplerate = wf.getframerate()
                        import numpy as np

                        audio_data = np.frombuffer(data, dtype=np.int16)
                        sd.play(audio_data, samplerate=samplerate)
                    return
                except Exception as sd_exc:
                    LOG.debug("sounddevice playback failed: %s", sd_exc)

        # Fallback system beep
        try:
            import winsound

            winsound.Beep(1200, 300)
        except Exception:
            pass

    def _play_file(self, category: str) -> None:
        filename = CATEGORY_FILES.get(category, "alert_drowsy.wav")
        self._play_audio_file(self.assets_dir / filename)

    def get_audio_bytes(self, category: str) -> bytes | None:
        filename = CATEGORY_FILES.get(category, "alert_drowsy.wav")
        audio_path = self.assets_dir / filename
        if audio_path.exists():
            try:
                return audio_path.read_bytes()
            except OSError:
                return None
        return None

    def browser_html(self, reason_or_category: str) -> str:
        category = (
            reason_or_category
            if reason_or_category in CATEGORY_FILES
            else self.classify_category(reason_or_category)
        )
        phrase = CATEGORY_PHRASES.get(category, "Wake up! Drowsiness detected. Hoshiyar ho jayen!")
        encoded_phrase = base64.b64encode(phrase.encode("utf-8")).decode("ascii")

        raw_audio = self.get_audio_bytes(category)
        if raw_audio:
            b64_audio = base64.b64encode(raw_audio).decode("ascii")
            return f"""<script>
(() => {{
  try {{
    const audio = new Audio("data:audio/wav;base64,{b64_audio}");
    audio.play().catch(e => console.debug("Audio autoplay prevented", e));
  }} catch(e) {{
    const text = atob("{encoded_phrase}");
    if ("speechSynthesis" in window) {{
      const ut = new SpeechSynthesisUtterance(text);
      ut.rate = 1.05;
      ut.pitch = 1.0;
      window.speechSynthesis.speak(ut);
    }}
  }}
}})();
</script>"""

        return f"""<script>
(() => {{
  const text = atob("{encoded_phrase}");
  if ("speechSynthesis" in window) {{
    const ut = new SpeechSynthesisUtterance(text);
    ut.rate = 1.05;
    ut.pitch = 1.0;
    window.speechSynthesis.speak(ut);
  }}
}})();
</script>"""


# Global singleton instance
VOICE = VoiceEngine()
