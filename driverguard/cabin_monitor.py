from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Iterable

from .trackers import RecklessDrivingTracker


@dataclass(frozen=True)
class CabinDetection:
    class_name: str
    confidence: float = 0.0
    box: tuple[int, int, int, int] | None = None


@dataclass
class CabinSnapshot:
    smoking: bool = False
    phone: bool = False
    seatbelt_fastened: bool = True
    phone_detected: bool = False
    phone_duration_seconds: float = 0.0
    reckless_detected: bool = False
    reckless_duration_seconds: float = 0.0
    driver_initialized: bool = False
    speed_kmh: float = 0.0
    detections: list[CabinDetection] = field(default_factory=list)
    events: list[dict[str, Any]] = field(default_factory=list)


class CabinMonitor:
    """CPU-friendly temporal gate for cabin violations.

    The detector is deliberately injectable so temporal rules remain testable
    when no cabin-specific weights are present on a deployment machine.
    """

    def __init__(
        self,
        detector: Callable[[Any], Iterable[CabinDetection]] | None = None,
        sample_interval: int = 4,
        seatbelt_detector: Callable[[Any], Iterable[CabinDetection]] | None = None,
        seatbelt_sample_interval: int = 5,
        phone_detector: Callable[[Any], Iterable[CabinDetection]] | None = None,
        reckless_detector: Callable[[Any], Iterable[CabinDetection]] | None = None,
        event_callback: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self.detector = detector
        self.sample_interval = max(1, sample_interval)
        self.seatbelt_detector = seatbelt_detector
        self.seatbelt_sample_interval = max(1, seatbelt_sample_interval)
        self.phone_detector = phone_detector
        self.reckless_detector = reckless_detector
        self.event_callback = event_callback
        self.frame_index = 0
        self._seatbelt_frame_index = 0
        self._cached_seatbelt_detections: list[CabinDetection] = []
        self._cached_phone_detections: list[CabinDetection] = []
        self._cached_reckless_detections: list[CabinDetection] = []
        self._reckless_tracker = RecklessDrivingTracker()
        self._phone_started: float | None = None
        self._cached_cabin_detections: list[CabinDetection] = []
        self._smoking_frames = 0
        self._phone_frames = 0
        self._seatbelt_started: float | None = None
        self._active_events: set[str] = set()
        self._driver_initialized = False
        self.snapshot = CabinSnapshot()

    @classmethod
    def from_model_path(
        cls,
        model_path: str | Path | None,
        seatbelt_model_path: str | Path | None = None,
        phone_model_path: str | Path | None = None,
        reckless_model_path: str | Path | None = None,
        **kwargs: Any,
    ) -> "CabinMonitor":
        path = Path(model_path) if model_path else None
        detector = cls._model_detector(path, confidence=0.45)
        seatbelt_path = Path(seatbelt_model_path) if seatbelt_model_path else None
        seatbelt_detector = (
            cls._model_detector(seatbelt_path, confidence=0.60)
            if seatbelt_path and seatbelt_path.exists()
            else None
        )
        phone_path = Path(phone_model_path) if phone_model_path else None
        phone_detector = (
            cls._model_detector(phone_path, confidence=0.50)
            if phone_path and phone_path.exists()
            else None
        )
        reckless_path = Path(reckless_model_path) if reckless_model_path else None
        reckless_detector = (
            cls._model_detector(reckless_path, confidence=0.65, native_labels=True)
            if reckless_path and reckless_path.exists()
            else None
        )
        return cls(
            detector=detector,
            seatbelt_detector=seatbelt_detector,
            phone_detector=phone_detector,
            reckless_detector=reckless_detector,
            **kwargs,
        )

    @staticmethod
    def _model_detector(
        path: Path | None,
        *,
        confidence: float,
        native_labels: bool = False,
    ) -> Callable[[Any], list[CabinDetection]] | None:
        if path is None or not path.exists():
            return None
        try:
            from ultralytics import YOLO

            model = YOLO(str(path))
        except (ImportError, OSError, RuntimeError, ValueError, TypeError):
            if not native_labels:
                return None
            try:
                import torch
                from rfdetr import RFDETRSmall

                checkpoint = torch.load(str(path), map_location="cpu", weights_only=False)
                classes = int(checkpoint["model"]["class_embed.bias"].shape[0] - 1)
                model = RFDETRSmall(
                    num_classes=classes,
                    resolution=320,
                    pretrain_weights=str(path),
                    trust_checkpoint=True,
                )
            except (ImportError, KeyError, OSError, RuntimeError, TypeError, ValueError):
                return None
            def detect_native(frame: Any) -> list[CabinDetection]:
                prediction = model.predict(frame, threshold=confidence, shape=(320, 320), include_source_image=False)
                return [
                    CabinDetection("reckless_behavior", float(score), tuple(int(value) for value in box))
                    for box, score in zip(prediction.xyxy, prediction.confidence)
                    if float(score) >= confidence
                ]
            return detect_native

        def detect(frame: Any) -> list[CabinDetection]:
            results = model(frame, conf=confidence, imgsz=320, verbose=False)
            detections: list[CabinDetection] = []
            for result in results:
                boxes = getattr(result, "boxes", None)
                if boxes is None:
                    continue
                names = getattr(result, "names", getattr(model, "names", {}))
                for box in boxes:
                    cls_id = int(box.cls[0].item())
                    xyxy = tuple(int(value) for value in box.xyxy[0].tolist())
                    name = names.get(cls_id, str(cls_id)) if isinstance(names, dict) else names[cls_id]
                    detections.append(CabinDetection(str(name), float(box.conf[0].item()), xyxy))
            return detections
        return detect

    def inspect(
        self,
        frame: Any,
        *,
        speed_kmh: float = 0.0,
        now: float | None = None,
        force: bool = False,
    ) -> CabinSnapshot:
        self.frame_index += 1
        cabin_sampled = force or self.frame_index % self.sample_interval == 0
        if cabin_sampled:
            self._cached_cabin_detections = (
                list(self.detector(frame)) if self.detector is not None else []
            )
            cabin_detections = self._cached_cabin_detections
        else:
            cabin_detections = self._cached_cabin_detections
        self._seatbelt_frame_index += 1
        if self.seatbelt_detector is not None and (
            force or self.frame_index % 6 == 2
        ):
            self._cached_seatbelt_detections = list(self.seatbelt_detector(frame))
        if self.phone_detector is not None and (
            force or self.frame_index % 6 == 5
        ):
            self._cached_phone_detections = list(self.phone_detector(frame))
        if self.reckless_detector is not None and (
            force or self.frame_index % 8 in {2, 6}
        ):
            self._cached_reckless_detections = list(self.reckless_detector(frame))
        detections = (
            cabin_detections
            + self._cached_seatbelt_detections
            + self._cached_phone_detections
            + self._cached_reckless_detections
        )
        return self.update(detections, speed_kmh=speed_kmh, now=now)

    def update(
        self,
        detections: Iterable[CabinDetection | dict[str, Any] | str],
        *,
        speed_kmh: float = 0.0,
        now: float | None = None,
    ) -> CabinSnapshot:
        current = time.monotonic() if now is None else now
        normalized = [self._normalize(item) for item in detections]
        names = {self._name(item.class_name) for item in normalized}
        smoking = bool(names & {"cigarette", "smoking", "vape", "cigarette smoke"})
        phone = bool(names & {"phone", "mobile phone", "cell phone", "smartphone"})
        phone = phone or bool(names & {"mobile phones", "mobile-phone"})
        reckless = any(
            item.confidence >= 0.65
            and (
                self._name(item.class_name) in {
                    "reckless",
                    "reckless behavior",
                    "reckless driving",
                    "dangerous driving",
                    "erratic posture",
                }
                or "reckless" in self._name(item.class_name)
                or "dangerous" in self._name(item.class_name)
            )
            for item in normalized
        )
        seatbelt = bool(names & {"seatbelt", "seat belt", "belt", "fastened"})
        unfastened = bool(names & {"no seatbelt", "no seat belt", "unfastened", "unbuckled"})
        driver = bool(names & {"face", "driver", "person"}) or self._driver_initialized
        self._driver_initialized = driver

        self._smoking_frames = self._smoking_frames + 1 if smoking else 0
        self._phone_frames = self._phone_frames + 1 if phone else 0
        if phone and self._phone_started is None:
            self._phone_started = current
        if not phone:
            self._phone_started = None
        if not smoking:
            self._active_events.discard("SMOKING_DETECTED")
        if not phone:
            self._active_events.discard("PHONE_DISTRACTION")
        if (unfastened or not seatbelt) and speed_kmh > 5.0:
            self._seatbelt_started = current if self._seatbelt_started is None else self._seatbelt_started
        else:
            self._seatbelt_started = None
            self._active_events.discard("SEATBELT_VIOLATION")

        events: list[dict[str, Any]] = []
        if self._smoking_frames >= 3:
            self._emit_once(events, "SMOKING_DETECTED", "Smoking detected in cabin", "WARNING")
        if self._phone_frames >= 4:
            self._emit_once(events, "PHONE_DISTRACTION", "Distracted driving! Please put your phone away", "WARNING")
        phone_duration = max(0.0, current - self._phone_started) if self._phone_started is not None else 0.0
        if phone_duration >= 1.5:
            self._emit_once(events, "PHONE_DISTRACTION", "Distracted driving! Please put your phone away", "WARNING")
        reckless_state = self._reckless_tracker.update(reckless, current)
        if bool(reckless_state["confirmed"]):
            self._emit_once(
                events,
                "RECKLESS_DRIVING",
                "Warning! Reckless driving behavior detected",
                "CRITICAL",
            )
        if self._seatbelt_started is not None and current - self._seatbelt_started >= 3.0:
            self._emit_once(events, "SEATBELT_VIOLATION", "Seatbelt violation while vehicle is moving", "HIGH")

        self.snapshot = CabinSnapshot(
            smoking=smoking,
            phone=phone,
            seatbelt_fastened=seatbelt and not unfastened,
            phone_detected=phone,
            phone_duration_seconds=phone_duration,
            reckless_detected=reckless,
            reckless_duration_seconds=float(reckless_state["duration"]),
            driver_initialized=self._driver_initialized,
            speed_kmh=speed_kmh,
            detections=normalized,
            events=events,
        )
        return self.snapshot

    def _emit_once(
        self,
        events: list[dict[str, Any]],
        event_type: str,
        description: str,
        severity: str,
    ) -> None:
        if event_type in self._active_events:
            return
        event = {
            "event_id": f"cabin-{event_type.lower()}-{uuid.uuid4().hex[:12]}",
            "event_type": event_type,
            "description": description,
            "severity": severity,
            "status": "NEW",
            "metadata": {"source": "cabin_monitor"},
        }
        self._active_events.add(event_type)
        events.append(event)
        if self.event_callback is not None:
            self.event_callback(event)

    @staticmethod
    def _normalize(item: CabinDetection | dict[str, Any] | str) -> CabinDetection:
        if isinstance(item, CabinDetection):
            return item
        if isinstance(item, str):
            return CabinDetection(item)
        return CabinDetection(
            str(item.get("class_name", item.get("name", ""))),
            float(item.get("confidence", 0.0)),
            tuple(item["box"]) if item.get("box") else None,
        )

    @staticmethod
    def _name(value: str) -> str:
        return " ".join(value.lower().replace("_", " ").replace("-", " ").split())
