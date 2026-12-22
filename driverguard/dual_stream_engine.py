from __future__ import annotations

import queue
import threading
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable

import numpy as np


@dataclass(frozen=True)
class DualStreamResult:
    eye_state: str | None
    eye_closure_seconds: float
    eye_open_probability: float | None
    gru_probability: float | None
    frame_index: int
    model_errors: tuple[str, ...] = ()


class _LatestWorker:
    """A one-item input/output worker that always prefers the newest frame."""

    def __init__(self, function: Callable[[Any], Any], name: str) -> None:
        self._function = function
        self._inputs: queue.Queue[Any] = queue.Queue(maxsize=1)
        self._outputs: queue.Queue[Any] = queue.Queue(maxsize=1)
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name=name, daemon=True)
        self.error: str | None = None
        self._thread.start()

    def submit(self, value: Any) -> None:
        try:
            self._inputs.put_nowait(value)
        except queue.Full:
            try:
                self._inputs.get_nowait()
            except queue.Empty:
                pass
            try:
                self._inputs.put_nowait(value)
            except queue.Full:
                pass

    def latest(self) -> Any | None:
        result = None
        while True:
            try:
                result = self._outputs.get_nowait()
            except queue.Empty:
                return result

    def close(self) -> None:
        self._stop.set()
        self._thread.join(timeout=2.0)

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                value = self._inputs.get(timeout=0.1)
            except queue.Empty:
                continue
            try:
                result = self._function(value)
                try:
                    self._outputs.put_nowait(result)
                except queue.Full:
                    self._outputs.get_nowait()
                    self._outputs.put_nowait(result)
            except Exception as exc:  # worker errors are surfaced in the result
                self.error = f"{type(exc).__name__}: {exc}"


def sliding_window(frames: Iterable[np.ndarray], length: int) -> np.ndarray | None:
    """Return one batch-shaped chronological window once enough frames exist."""
    values = list(frames)
    if length <= 0 or len(values) < length:
        return None
    return np.expand_dims(np.asarray(values[-length:], dtype=np.float32), axis=0)


def _candidate_paths(root: Path, names: tuple[str, ...]) -> list[Path]:
    return [root / name for name in names]


class DualStreamEngine:
    """CPU-safe eye/GRU inference with cached outputs and bounded workers."""

    def __init__(
        self,
        root: str | Path | None = None,
        *,
        eye_model: Any | None = None,
        gru_model: Any | None = None,
        eye_loader: Callable[[Path], Any] | None = None,
        gru_loader: Callable[[Path], Any] | None = None,
        eye_interval: int = 2,
        gru_interval: int = 16,
        sequence_length: int = 8,
        lazy: bool = False,
    ) -> None:
        self.root = Path(root) if root is not None else Path(__file__).resolve().parents[1]
        self.eye_interval = max(1, eye_interval)
        self.gru_interval = max(1, gru_interval)
        self.sequence_length = max(1, sequence_length)
        self.frame_index = 0
        self._frames: deque[np.ndarray] = deque(maxlen=self.sequence_length)
        self._eye_open_probability: float | None = None
        self._eye_state: str | None = None
        self._gru_probability: float | None = None
        self._closure_started: float | None = None
        self._closure_seconds = 0.0
        self._last_timestamp: float | None = None
        self.model_errors: list[str] = []

        self.eye_model = eye_model
        self.gru_model = gru_model
        self._eye_loader = eye_loader
        self._gru_loader = gru_loader
        self._models_initialized = False
        self._eye_worker: _LatestWorker | None = None
        self._gru_worker: _LatestWorker | None = None
        if not lazy:
            self._initialize_models()

    def _initialize_models(self) -> None:
        if self._models_initialized:
            return
        if self.eye_model is None:
            self.eye_model = self._load(
                _candidate_paths(
                    self.root,
                    (
                        "export/driveguard_mrl_eye.keras",
                        "models/driveguard_mrl_eye.keras",
                        "checkpoints/best_mrl_eye.keras",
                        "models/best_mrl_eye.keras",
                    ),
                ),
                self._eye_loader,
                "eye",
            )
        if self.gru_model is None:
            self.gru_model = self._load(
                _candidate_paths(
                    self.root,
                    (
                        "export/driveguard_drowsiness_mobilenet_gru.keras",
                        "models/driveguard_drowsiness_mobilenet_gru.keras",
                    ),
                ),
                self._gru_loader,
                "gru",
            )
        self._eye_worker = _LatestWorker(self._predict_eye_with_model, "driveguard-eye")
        self._gru_worker = _LatestWorker(self._predict_gru, "driveguard-gru")
        self._models_initialized = True

    def _load(
        self,
        candidates: list[Path],
        loader: Callable[[Path], Any] | None,
        label: str,
    ) -> Any | None:
        existing = next((path for path in candidates if path.exists()), None)
        if existing is None:
            self.model_errors.append(f"{label} model not found")
            return None
        try:
            if loader is not None:
                return loader(existing)
            import tensorflow as tf

            return tf.keras.models.load_model(existing, compile=False)
        except (ImportError, OSError, ValueError, RuntimeError) as exc:
            self.model_errors.append(f"{label} model unavailable: {exc}")
            return None

    @staticmethod
    def _predict_eye(image: np.ndarray) -> tuple[float, str]:
        raise RuntimeError("eye prediction function was not initialized")

    def _predict_eye_with_model(self, image: np.ndarray) -> tuple[float, str]:
        if self.eye_model is None:
            raise RuntimeError("eye model is unavailable")
        import cv2

        tensor = cv2.resize(np.asarray(image), (160, 160)).astype(np.float32)
        tensor = np.expand_dims(tensor, axis=0)
        raw = float(np.asarray(self.eye_model(tensor, training=False)).reshape(-1)[0])
        probability = raw if 0.0 <= raw <= 1.0 else float(1.0 / (1.0 + np.exp(-raw)))
        return probability, ("Open Eye" if probability >= 0.5 else "Closed Eye")

    def update_eye_state(self, state: str, timestamp: float) -> DualStreamResult:
        """Apply a trusted eye classification, useful for integrations and tests."""
        self._eye_state = state
        if state == "Closed Eye":
            if self._closure_started is None:
                self._closure_started = timestamp
            self._closure_seconds = max(0.0, timestamp - self._closure_started)
        else:
            self._closure_started = None
            self._closure_seconds = 0.0
        return DualStreamResult(
            self._eye_state,
            self._closure_seconds,
            self._eye_open_probability,
            self._gru_probability,
            self.frame_index,
            tuple(self.model_errors),
        )

    def _predict_gru(self, sequence: np.ndarray) -> float:
        if self.gru_model is None:
            raise RuntimeError("GRU model is unavailable")
        raw = float(np.asarray(self.gru_model(sequence, training=False)).reshape(-1)[0])
        return raw if 0.0 <= raw <= 1.0 else float(1.0 / (1.0 + np.exp(-raw)))

    def update(
        self,
        frame: np.ndarray,
        *,
        timestamp: float | None = None,
        eye_crop: np.ndarray | None = None,
    ) -> DualStreamResult:
        now = time.monotonic() if timestamp is None else timestamp
        self._initialize_models()
        self.frame_index += 1
        rgb = frame[..., ::-1] if frame.ndim == 3 and frame.shape[-1] == 3 else frame
        resized = np.asarray(
            __import__("cv2").resize(rgb, (160, 160)), dtype=np.float32
        )
        self._frames.append(resized)
        if self.frame_index % self.eye_interval == 0 and self.eye_model is not None:
            crop = eye_crop if eye_crop is not None else resized
            if self._eye_worker is not None:
                self._eye_worker.submit(crop)
        if (
            self.frame_index % self.gru_interval == 0
            and len(self._frames) >= self.sequence_length
            and self.gru_model is not None
        ):
            window = sliding_window(self._frames, self.sequence_length)
            if window is not None:
                if self._gru_worker is not None:
                    self._gru_worker.submit(window)

        eye_result = self._eye_worker.latest() if self._eye_worker is not None else None
        if eye_result is not None:
            self._eye_open_probability, self._eye_state = eye_result
        gru_result = self._gru_worker.latest() if self._gru_worker is not None else None
        if gru_result is not None:
            self._gru_probability = float(gru_result)
        if self._eye_state == "Closed Eye":
            if self._closure_started is None:
                self._closure_started = now
            self._closure_seconds = max(0.0, now - self._closure_started)
        else:
            self._closure_started = None
            self._closure_seconds = 0.0
        self._last_timestamp = now
        errors = tuple(self.model_errors + [
            error for error in (
                self._eye_worker.error if self._eye_worker is not None else None,
                self._gru_worker.error if self._gru_worker is not None else None,
            ) if error
        ])
        return DualStreamResult(
            self._eye_state,
            self._closure_seconds,
            self._eye_open_probability,
            self._gru_probability,
            self.frame_index,
            errors,
        )

    def close(self) -> None:
        if self._eye_worker is not None:
            self._eye_worker.close()
        if self._gru_worker is not None:
            self._gru_worker.close()
