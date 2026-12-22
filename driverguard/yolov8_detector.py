from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


CLASS_NAMES = ("Awake", "Drowsy", "Fatigue")


@dataclass(frozen=True)
class YoloDetection:
    class_id: int
    class_name: str
    confidence: float
    box: tuple[int, int, int, int]


class YoloV8DrowsinessDetector:
    """CPU-friendly YOLOv8 inference with cached detections between samples."""

    def __init__(
        self,
        model_path: str | Path,
        *,
        frame_interval: int = 3,
        confidence: float = 0.65,
        image_size: int = 320,
        model: Any | None = None,
    ) -> None:
        if model is None:
            from ultralytics import YOLO

            model = YOLO(str(model_path))
        self.model = model
        self.frame_interval = max(1, frame_interval)
        self.confidence = confidence
        self.image_size = image_size
        self.frame_index = 0
        self.cached: list[YoloDetection] = []

    def detect(self, frame: Any, *, force: bool = False) -> list[YoloDetection]:
        self.frame_index += 1
        if not force and self.frame_index % self.frame_interval:
            return self.cached

        results = self.model(
            frame,
            conf=self.confidence,
            imgsz=self.image_size,
            verbose=False,
        )
        names = getattr(self.model, "names", CLASS_NAMES)
        detections: list[YoloDetection] = []
        for result in results:
            boxes = getattr(result, "boxes", None)
            if boxes is None:
                continue
            for box in boxes:
                class_id = int(box.cls[0].item())
                class_name = (
                    str(names.get(class_id, class_id))
                    if isinstance(names, dict)
                    else str(names[class_id])
                )
                coordinates = tuple(int(value) for value in box.xyxy[0].tolist())
                detections.append(
                    YoloDetection(
                        class_id=class_id,
                        class_name=class_name,
                        confidence=float(box.conf[0].item()),
                        box=coordinates,
                    )
                )
        self.cached = detections
        return detections


def strongest_state(detections: list[YoloDetection]) -> tuple[str | None, float | None]:
    candidates = [
        detection for detection in detections
        if detection.class_id in range(len(CLASS_NAMES))
        or detection.class_name in CLASS_NAMES
    ]
    if not candidates:
        return None, None
    detection = max(candidates, key=lambda item: item.confidence)
    class_name = detection.class_name.title()
    if class_name not in CLASS_NAMES and 0 <= detection.class_id < len(CLASS_NAMES):
        class_name = CLASS_NAMES[detection.class_id]
    return class_name, detection.confidence
