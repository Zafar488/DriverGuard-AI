from __future__ import annotations

import logging
import os
import queue
import threading
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import cv2
import numpy as np

LOG = logging.getLogger("driveguard.blackbox")


class BlackboxRecorder:
    """Circular rolling-buffer dashcam & incident video recorder."""

    def __init__(
        self,
        output_dir: str | Path | None = None,
        pre_event_frames: int | None = None,
        post_event_frames: int | None = None,
        buffer_seconds: float | None = None,
        post_event_seconds: float | None = None,
        fps: float = 25.0,
        on_incident_saved: Callable[[str, str], None] | None = None,
    ) -> None:
        if output_dir is not None:
            self.output_dir = Path(output_dir)
        else:
            self.output_dir = Path(__file__).resolve().parent.parent / "incidents"
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.fps = fps
        if buffer_seconds is not None:
            calc_pre = int(buffer_seconds * fps)
        else:
            calc_pre = pre_event_frames if pre_event_frames is not None else 300

        if post_event_seconds is not None:
            calc_post = int(post_event_seconds * fps)
        else:
            calc_post = post_event_frames if post_event_frames is not None else 150

        self.pre_event_frames = max(1, calc_pre)
        self.post_event_frames = max(1, calc_post)
        self.on_incident_saved = on_incident_saved

        self._circular_buffer: deque[tuple[np.ndarray, float]] = deque(maxlen=self.pre_event_frames)
        self._lock = threading.Lock()
        self._last_saved_path: str | None = None

        # Active recording state
        self._active_sessions: list[dict[str, Any]] = []
        self._encode_queue: queue.Queue[tuple[str, str, list[tuple[np.ndarray, float]]]] = queue.Queue(maxsize=32)
        self._stop_event = threading.Event()
        self._worker_thread = threading.Thread(target=self._encoder_loop, name="blackbox-encoder", daemon=True)
        self._worker_thread.start()

    @property
    def is_recording(self) -> bool:
        with self._lock:
            return len(self._active_sessions) > 0

    @property
    def buffer_frames(self) -> int:
        return self.pre_event_frames

    @property
    def buffer(self) -> deque[tuple[np.ndarray, float]]:
        return self._circular_buffer

    @property
    def last_saved_path(self) -> str | None:
        with self._lock:
            return self._last_saved_path

    def push_frame(self, frame: np.ndarray, timestamp: float | None = None) -> None:
        now = time.monotonic() if timestamp is None else timestamp
        with self._lock:
            # Store scaled/lightweight copy in circular buffer
            self._circular_buffer.append((frame.copy(), now))

            # Feed active post-event sessions
            finished_sessions = []
            for session in self._active_sessions:
                session["frames"].append((frame.copy(), now))
                session["remaining_frames"] -= 1
                if session["remaining_frames"] <= 0:
                    finished_sessions.append(session)

            for session in finished_sessions:
                self._active_sessions.remove(session)
                try:
                    self._encode_queue.put_nowait(
                        (session["event_id"], session["reason"], session["frames"])
                    )
                except queue.Full:
                    LOG.warning("Blackbox encode queue full; dropping recording for %s", session["event_id"])

    def trigger(
        self,
        event_id: str,
        reason: str = "CRITICAL_SAFETY_ALERT",
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Lock the rolling buffer and start post-event frame collection."""
        with self._lock:
            # Check if this event is already recording
            for session in self._active_sessions:
                if session["event_id"] == event_id:
                    return session["target_path"]

            now = datetime.now(timezone.utc)
            timestamp_str = now.strftime("%Y%m%d_%H%M%S")
            filename = f"blackbox_{timestamp_str}_{event_id[:12]}.mp4"
            target_path = str(self.output_dir / filename)

            # Copy pre-event frames from circular buffer
            pre_frames = list(self._circular_buffer)
            session = {
                "event_id": event_id,
                "reason": reason,
                "target_path": target_path,
                "frames": pre_frames,
                "remaining_frames": self.post_event_frames,
                "metadata": metadata or {},
            }
            self._active_sessions.append(session)
            LOG.info("Blackbox trigger engaged for %s: %s (pre-frames: %d)", event_id, reason, len(pre_frames))
            return target_path

    def _encoder_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                event_id, reason, frames = self._encode_queue.get(timeout=0.5)
            except queue.Empty:
                continue

            try:
                self._compile_mp4(event_id, reason, frames)
            except Exception as exc:
                LOG.error("Failed to compile blackbox video for %s: %s", event_id, exc)
            finally:
                self._encode_queue.task_done()

    def _compile_mp4(
        self,
        event_id: str,
        reason: str,
        frames: list[tuple[np.ndarray, float]],
    ) -> str | None:
        if not frames:
            return None

        sample_frame = frames[0][0]
        height, width = sample_frame.shape[:2]
        now_str = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        filename = f"blackbox_{now_str}_{event_id[:12]}.mp4"
        output_file = self.output_dir / filename

        # Video writer setup
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(output_file), fourcc, self.fps, (width, height))
        if not writer.isOpened():
            # Fallback codec
            fourcc = cv2.VideoWriter_fourcc(*"XVID")
            output_file = output_file.with_suffix(".avi")
            writer = cv2.VideoWriter(str(output_file), fourcc, self.fps, (width, height))

        if not writer.isOpened():
            LOG.error("Could not open VideoWriter for %s", output_file)
            return None

        try:
            for idx, (img, ts) in enumerate(frames):
                annotated = img.copy()
                # Watermark banner
                cv2.rectangle(annotated, (0, 0), (width, 28), (10, 15, 25), -1)
                text = f"DRIVEGUARD BLACKBOX | {reason.upper()} | EV: {event_id[:10]} | FR: {idx+1}/{len(frames)}"
                cv2.putText(
                    annotated,
                    text,
                    (10, 19),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.46,
                    (50, 220, 255),
                    1,
                    cv2.LINE_AA,
                )
                writer.write(annotated)
        finally:
            writer.release()

        saved_path = str(output_file.resolve())
        with self._lock:
            self._last_saved_path = saved_path
        LOG.info("Blackbox incident video preserved: %s (%d frames)", saved_path, len(frames))
        if self.on_incident_saved is not None:
            try:
                self.on_incident_saved(event_id, saved_path)
            except Exception as cb_exc:
                LOG.warning("Blackbox callback error: %s", cb_exc)
        return saved_path

    @property
    def _save_thread(self) -> threading.Thread:
        return self._worker_thread

    def trigger_event(
        self,
        reason: str = "CRITICAL_SAFETY_ALERT",
        event_id: str | None = None,
        vehicle_id: str = "UNKNOWN",
        speed_kmh: float = 0.0,
        metadata: dict[str, Any] | None = None,
    ) -> bool:
        if self.is_recording:
            return False
        ev_id = event_id or f"ev_{int(time.time() * 1000)}"
        meta = metadata or {}
        meta.update({"vehicle_id": vehicle_id, "speed_kmh": speed_kmh})
        self.trigger(event_id=ev_id, reason=reason, metadata=meta)
        return True

    def wait_for_completion(self, timeout: float = 10.0) -> bool:
        """Wait until active recording and queued encoding finishes."""
        start = time.monotonic()
        while time.monotonic() - start < timeout:
            with self._lock:
                if len(self._active_sessions) == 0 and self._encode_queue.unfinished_tasks == 0:
                    return True
            time.sleep(0.05)
        return False

    def list_recordings(self, limit: int = 50) -> list[dict[str, Any]]:
        """Return list of saved blackbox recordings sorted latest first."""
        records: list[dict[str, Any]] = []
        if not self.output_dir.exists():
            return records

        for file in sorted(self.output_dir.glob("blackbox_*.*"), key=os.path.getmtime, reverse=True):
            if file.suffix.lower() in {".mp4", ".avi", ".mov"}:
                stat = file.stat()
                records.append(
                    {
                        "filename": file.name,
                        "path": str(file.resolve()),
                        "size_bytes": stat.st_size,
                        "size_mb": round(stat.st_size / (1024 * 1024), 2),
                        "modified_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
                    }
                )
            if len(records) >= limit:
                break
        return records

    def close(self) -> None:
        self._stop_event.set()
        if self._worker_thread.is_alive():
            self._worker_thread.join(timeout=2.0)
