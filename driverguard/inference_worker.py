from __future__ import annotations

import queue
import threading
import traceback
from typing import Any, Callable


class InferenceWorker:
    """Run a frame processor off the WebRTC callback with one-frame backpressure."""

    def __init__(self, processor: Callable[[Any], Any]) -> None:
        self._processor = processor
        self._inputs: queue.Queue[Any] = queue.Queue(maxsize=1)
        self._outputs: queue.Queue[Any] = queue.Queue(maxsize=1)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="driveguard-inference", daemon=True)
        self._last_error: str | None = None
        self._error_lock = threading.Lock()
        self._thread.start()

    def submit(self, frame: Any) -> None:
        try:
            self._inputs.put_nowait(frame)
        except queue.Full:
            try:
                self._inputs.get_nowait()
            except queue.Empty:
                pass
            try:
                self._inputs.put_nowait(frame)
            except queue.Full:
                pass

    def latest(self) -> Any | None:
        result = None
        while True:
            try:
                result = self._outputs.get_nowait()
            except queue.Empty:
                return result

    @property
    def last_error(self) -> str | None:
        with self._error_lock:
            return self._last_error

    def close(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2.0)

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                frame = self._inputs.get(timeout=0.1)
            except queue.Empty:
                continue
            try:
                result = self._processor(frame)
                try:
                    self._outputs.put_nowait(result)
                except queue.Full:
                    try:
                        self._outputs.get_nowait()
                    except queue.Empty:
                        pass
                    try:
                        self._outputs.put_nowait(result)
                    except queue.Full:
                        pass
            except Exception as exc:
                with self._error_lock:
                    self._last_error = f"{type(exc).__name__}: {exc}"
                traceback.print_exc()
