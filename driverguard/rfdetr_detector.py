from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class DrowsinessDetection:
    class_name: str
    confidence: float
    box: tuple[int, int, int, int]


class RfDetrDetector:
    """Throttled, single-model detector for real-time driver-state inference."""

    def __init__(
        self,
        model_path: str | Path,
        *,
        frame_interval: int = 2,
        confidence: float = 0.60,
        image_size: int = 320,
    ) -> None:
        try:
            from ultralytics import YOLO

            self.model = YOLO(str(model_path))
            self._native = False
        except (TypeError, ValueError):
            import torch
            from rfdetr import RFDETRSmall

            checkpoint = torch.load(str(model_path), map_location="cpu", weights_only=False)
            state_dict = checkpoint["model"]
            class_bias = state_dict["class_embed.bias"]
            self.model = RFDETRSmall(
                num_classes=int(class_bias.shape[0] - 1),
                resolution=image_size,
                pretrain_weights=str(model_path),
                trust_checkpoint=True,
            )
            self._native = True
        self.frame_interval = max(1, frame_interval)
        self.confidence = confidence
        self.image_size = image_size
        self.frame_index = 0
        self.cached: list[DrowsinessDetection] = []

    def detect(self, frame: Any, *, force: bool = False) -> list[DrowsinessDetection]:
        self.frame_index += 1
        if not force and self.frame_index % self.frame_interval:
            return self.cached

        detections: list[DrowsinessDetection] = []
        if self._native:
            results = self.model.predict(
                frame,
                threshold=self.confidence,
                shape=(self.image_size, self.image_size),
                include_source_image=False,
            )
            names = getattr(self.model, "class_names", [])
            for box, index, confidence in zip(results.xyxy, results.class_id, results.confidence):
                if float(confidence) < self.confidence:
                    continue
                class_id = int(index)
                class_name = str(names[class_id]) if class_id < len(names) else str(class_id)
                coordinates = tuple(int(value) for value in box)
                detections.append(DrowsinessDetection(class_name, float(confidence), coordinates))
        else:
            results = self.model(
                frame,
                conf=self.confidence,
                imgsz=self.image_size,
                verbose=False,
            )
            names = getattr(self.model, "names", {})
            for result in results:
                boxes = getattr(result, "boxes", None)
                if boxes is None:
                    continue
                for box in boxes:
                    class_id = int(box.cls[0].item())
                    class_name = str(names.get(class_id, class_id)) if isinstance(names, dict) else str(names[class_id])
                    coordinates = tuple(int(value) for value in box.xyxy[0].tolist())
                    detections.append(DrowsinessDetection(class_name, float(box.conf[0].item()), coordinates))
        self.cached = detections
        return detections


def state_from_detections(
    detections: list[DrowsinessDetection],
) -> tuple[str | None, float | None, bool, float]:
    """Map model labels to the temporal signals consumed by RiskEngine."""
    closed: list[float] = []
    open_eye: list[float] = []
    yawn: list[float] = []
    for detection in detections:
        label = detection.class_name.lower().replace("-", "_").replace(" ", "_")
        if "closed" in label and "eye" in label:
            closed.append(detection.confidence)
        elif "open" in label and "eye" in label:
            open_eye.append(detection.confidence)
        elif "yawn" in label or "mouth_open" in label or "open_mouth" in label:
            yawn.append(detection.confidence)

    if closed and not open_eye:
        return "Closed Eye", max(closed), bool(yawn), max(yawn, default=0.0)
    if open_eye:
        return "Open Eye", max(open_eye), bool(yawn), max(yawn, default=0.0)
    return None, None, bool(yawn), max(yawn, default=0.0)
