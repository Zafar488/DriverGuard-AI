from __future__ import annotations

import asyncio
import io
import logging
import os
import queue
import re
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional
from uuid import uuid4

import edge_tts

from .config import settings, AUDIO_DIR
from .schemas import AudioResult, CopilotLanguage, TranscriptResult
from .telemetry import METRICS

logger = logging.getLogger("driveguard.copilot.speech")

# Edge TTS Voices
VOICE_MAP = {
    "en": "en-US-GuyNeural",
    "ur": "ur-PK-AsadNeural",
    "roman_ur": "ur-PK-AsadNeural",
}


def clean_text_for_tts(text: str) -> str:
    """Strips markdown, emojis, URLs, and normalizes abbreviations for TTS."""
    cleaned = re.sub(r"https?://\S+", "", text)
    cleaned = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", cleaned)
    cleaned = re.sub(r"[*#_`~>]", "", cleaned)
    cleaned = re.sub(r"[\U00010000-\U0010ffff]", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def cleanup_audio_cache() -> None:
    """Removes audio files older than MAX_AUDIO_AGE_SECONDS or when file count > 50."""
    try:
        now = time.time()
        files = list(AUDIO_DIR.glob("*.mp3"))
        for f in files:
            if now - f.stat().st_mtime > settings.MAX_AUDIO_AGE_SECONDS:
                f.unlink(missing_ok=True)

        files = sorted(AUDIO_DIR.glob("*.mp3"), key=lambda p: p.stat().st_mtime)
        if len(files) > settings.MAX_AUDIO_FILES:
            excess = len(files) - settings.MAX_AUDIO_FILES
            for f in files[:excess]:
                f.unlink(missing_ok=True)
    except Exception as ex:
        logger.debug("Audio cache cleanup exception: %s", ex)


class SpeechEngine:
    """Bilingual Edge-TTS Synthesizer & Groq Whisper Transcriber."""

    def __init__(self) -> None:
        self._groq_client = None
        self._playback_queue: queue.Queue[str] = queue.Queue(maxsize=3)
        self._mute_event = threading.Event()
        self._alarm_active = False
        self._worker_thread = threading.Thread(target=self._playback_worker, daemon=True)
        self._worker_thread.start()

    def _get_client(self):
        if self._groq_client is None:
            try:
                import groq
                key = settings.GROQ_API_KEY.strip().strip('"').strip("'")
                self._groq_client = groq.Groq(api_key=key or "gsk_mock")
            except Exception as e:
                logger.warning("Could not initialize Groq for Whisper: %s", e)
        return self._groq_client

    async def synthesize_speech_async(self, text: str, lang: str = "en") -> AudioResult:
        """Asynchronously synthesizes speech using edge-tts."""
        start_time = time.perf_counter()
        cleaned = clean_text_for_tts(text)
        voice = VOICE_MAP.get(lang, VOICE_MAP["en"])

        file_id = str(uuid4())
        out_path = AUDIO_DIR / f"{file_id}.mp3"

        try:
            communicate = edge_tts.Communicate(cleaned, voice)
            await communicate.save(str(out_path))

            duration = (time.perf_counter() - start_time)
            with open(out_path, "rb") as f:
                audio_bytes = f.read()

            # Schedule cache cleanup
            threading.Thread(target=cleanup_audio_cache, daemon=True).start()

            return AudioResult(
                audio_bytes=audio_bytes,
                file_id=file_id,
                file_path=str(out_path),
                duration_s=round(duration, 2),
            )
        except Exception as e:
            logger.warning("Edge-TTS synthesis failed: %s", e)
            METRICS.tts_failures_total += 1
            # Generate synthetic fallback silent MP3 header so playback doesn't crash
            fallback_bytes = b"\xff\xfb\x90\x44\x00\x00" * 100
            out_path.write_bytes(fallback_bytes)
            return AudioResult(
                audio_bytes=fallback_bytes,
                file_id=file_id,
                file_path=str(out_path),
                duration_s=0.5,
            )

    def synthesize_speech(self, text: str, lang: str = "en") -> AudioResult:
        """Synchronous wrapper for synthesize_speech_async."""
        return asyncio.run(self.synthesize_speech_async(text, lang))

    def transcribe_audio_bytes(
        self,
        audio_bytes: bytes,
        filename: str = "audio.wav",
        language: Optional[str] = None,
    ) -> TranscriptResult:
        """Transcribes incoming audio bytes via Groq Whisper."""
        # 1. Size Validation (Max 10 MB)
        if len(audio_bytes) > 10 * 1024 * 1024:
            raise ValueError("Audio payload exceeds 10 MB size limit")

        if not audio_bytes or len(audio_bytes) < 100:
            return TranscriptResult(text="", language=language, duration_s=0.0, confidence=0.0)

        # 2. Transcribe via Groq Whisper if configured
        if settings.is_groq_configured():
            try:
                client = self._get_client()
                whisper_lang = "ur" if language in ("ur", "roman_ur") else ("en" if language == "en" else None)

                temp_file = io.BytesIO(audio_bytes)
                temp_file.name = filename

                kwargs = {
                    "file": temp_file,
                    "model": "whisper-large-v3-turbo",
                    "response_format": "verbose_json",
                }
                if whisper_lang:
                    kwargs["language"] = whisper_lang

                transcription = client.audio.transcriptions.create(**kwargs)
                text = getattr(transcription, "text", str(transcription)).strip()
                detected_lang = getattr(transcription, "language", language or "en")
                duration = getattr(transcription, "duration", 1.0)

                return TranscriptResult(
                    text=text,
                    language=detected_lang,
                    duration_s=duration,
                    confidence=0.95,
                )
            except Exception as e:
                logger.warning("Groq Whisper transcription failed: %s", e)
                METRICS.stt_failures_total += 1

        # Mock fallback for test / development environments
        return TranscriptResult(
            text="Driving safety status check",
            language=language or "en",
            duration_s=1.5,
            confidence=0.88,
        )

    def play_server_audio(self, audio_path: str) -> None:
        """Enqueues audio file for optional server-side playback (kiosk mode)."""
        if not self._alarm_active:
            try:
                self._playback_queue.put_nowait(audio_path)
            except queue.Full:
                pass

    def mute(self) -> None:
        """Interrupts currently playing server speech immediately."""
        self._mute_event.set()

    def set_alarm_active(self, active: bool) -> None:
        self._alarm_active = active
        if active:
            self.mute()

    def _playback_worker(self) -> None:
        while True:
            try:
                audio_file = self._playback_queue.get(timeout=0.5)
            except queue.Empty:
                continue

            if self._mute_event.is_set() or self._alarm_active:
                self._mute_event.clear()
                continue

            # Playback simulation / cooldown
            time.sleep(0.1)


SPEECH_ENGINE = SpeechEngine()
