from __future__ import annotations

import cv2
import numpy as np
from PIL import Image, ImageOps


def preprocess_eye_crop(image: np.ndarray | Image.Image, target_size: tuple[int, int] = (160, 160)) -> np.ndarray:
    """Preprocess eye crop image to 160x160 RGB tensor in 0..255 range for EfficientNetB0."""
    if isinstance(image, np.ndarray):
        rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        pil_img = Image.fromarray(rgb)
    else:
        pil_img = image

    resized = ImageOps.exif_transpose(pil_img).convert("RGB").resize(target_size)
    tensor = np.asarray(resized, dtype=np.float32)[None, ...]
    return tensor
