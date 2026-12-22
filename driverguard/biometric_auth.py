"""
DriveGuard-AI — Real-Time Biometric Face-ID Authentication Engine
Performs pose-invariant 3D facial verification against the enrolled multi-pose prototype bank,
managing zero-click ignition locking and intruder lockdown states.
"""

from __future__ import annotations

import logging
import pickle
import time
from pathlib import Path
from typing import Optional, Dict, Any, Tuple

import numpy as np

LOG = logging.getLogger("driveguard.biometric_auth")

DEFAULT_MODEL_PATH = (
    Path(__file__).resolve().parent.parent / "ai_models" / "trained_models" / "owner_face_biometric.pkl"
)

# 10 Key Anatomical Landmarks (matches training pipeline)
KEY_LANDMARKS = [1, 152, 33, 263, 133, 362, 61, 291, 234, 454]


def extract_48d_embedding(landmarks: Any) -> np.ndarray:
    """
    Extract a 48-dimensional scale- and pose-invariant 3D geometric embedding.
    """
    if hasattr(landmarks, "__getitem__"):
        pts = np.array(
            [[landmarks[idx].x, landmarks[idx].y, landmarks[idx].z] for idx in KEY_LANDMARKS],
            dtype=np.float64,
        )
    elif isinstance(landmarks, np.ndarray):
        pts = landmarks.astype(np.float64)
    else:
        raise ValueError("Unsupported landmarks type for embedding extraction")

    iod = np.linalg.norm(pts[2] - pts[3])
    if iod < 1e-6:
        iod = 1.0

    pairs = []
    n = len(KEY_LANDMARKS)
    for i in range(n):
        for j in range(i + 1, n):
            pairs.append(np.linalg.norm(pts[i] - pts[j]) / iod)

    eyes_center = (pts[2] + pts[3]) / 2.0
    upper_face = np.linalg.norm(pts[0] - eyes_center) + 1e-6
    lower_face = np.linalg.norm(pts[0] - pts[1])
    ratio1 = lower_face / upper_face

    cheek_span = np.linalg.norm(pts[8] - pts[9]) + 1e-6
    ratio2 = iod / cheek_span

    mouth_width = np.linalg.norm(pts[6] - pts[7])
    ratio3 = mouth_width / (iod + 1e-6)

    emb = np.array(pairs + [ratio1, ratio2, ratio3], dtype=np.float32)
    norm = np.linalg.norm(emb)
    if norm > 1e-6:
        emb = emb / norm
    return emb


class OwnerBiometricAuthenticator:
    """
    Zero-click local face-ID biometric authenticator for vehicle ignition control.
    """

    def __init__(self, model_path: Optional[Path] = None) -> None:
        self.model_path = model_path or DEFAULT_MODEL_PATH
        self.owner_name = "Zafar Ullah"
        self.prototypes: Optional[np.ndarray] = None
        self.classifier = None
        self.cosine_threshold = 0.90
        self.prob_threshold = 0.70

        # State tracking
        self._last_timestamp: Optional[float] = None
        self._unauthorized_elapsed: float = 0.0
        self._last_auth_status: str = "NO_FACE"
        self._cached_result: Dict[str, Any] = {
            "auth_status": "NO_FACE",
            "ignition_unlocked": False,
            "driver_name": None,
            "auth_confidence": 0.0,
            "max_similarity": 0.0,
        }

        self.load_model()

    def load_model(self) -> bool:
        """Load or retrain the owner face-ID biometric model."""
        if not self.model_path.exists():
            LOG.warning("Biometric model not found at %s. Attempting auto-training...", self.model_path)
            try:
                from ai_models.training.train_owner_faceid import train_owner_faceid_model
                train_owner_faceid_model(output_path=self.model_path)
            except Exception as e:
                LOG.error("Failed to auto-train biometric model: %s", e)
                return False

        try:
            with open(self.model_path, "rb") as f:
                data = pickle.load(f)
            self.owner_name = data.get("owner_name", "Zafar Ullah")
            self.prototypes = data.get("enrolled_prototypes")
            self.classifier = data.get("classifier")
            self.cosine_threshold = data.get("cosine_threshold", 0.90)
            self.prob_threshold = data.get("prob_threshold", 0.70)
            LOG.info(
                "Biometric model loaded successfully for '%s' (%d prototypes)",
                self.owner_name,
                len(self.prototypes) if self.prototypes is not None else 0,
            )
            return True
        except Exception as e:
            LOG.error("Error loading biometric model from %s: %s", self.model_path, e)
            return False

    def verify_embedding(self, emb: np.ndarray) -> Tuple[bool, float, float]:
        """
        Verify an extracted 48-D embedding against multi-pose prototypes and classifier.
        Returns: (is_authorized, confidence_pct, max_similarity)
        """
        if self.prototypes is None:
            return False, 0.0, 0.0

        # Max cosine similarity across all enrolled head poses
        sims = np.dot(self.prototypes, emb)
        max_sim = float(np.max(sims))

        # Classifier posterior probability
        prob = 0.0
        if self.classifier is not None:
            try:
                prob = float(self.classifier.predict_proba([emb])[0, 1])
            except Exception:
                prob = 0.0

        is_match = (max_sim >= self.cosine_threshold) or (prob >= self.prob_threshold)

        # Calibrated confidence percentage (0% to 100%)
        # 0.90 similarity maps to ~90%, 0.99 maps to 99%
        raw_conf = max(0.0, (max_sim - 0.50) / 0.50) * 100.0
        confidence = float(np.clip(raw_conf, 0.0, 99.8))

        return is_match, round(confidence, 1), round(max_sim, 4)

    def evaluate_frame(self, landmarks: Any, now: Optional[float] = None) -> Dict[str, Any]:
        """
        Evaluate live frame landmarks, applying the 1.5s grace period and instant ignition locking.
        """
        if now is None:
            now = time.monotonic()

        dt = 0.05
        if self._last_timestamp is not None:
            dt = max(0.0, now - self._last_timestamp)
        self._last_timestamp = now

        if landmarks is None:
            # No face detected in frame
            self._unauthorized_elapsed = 0.0
            self._cached_result = {
                "auth_status": "NO_FACE",
                "ignition_unlocked": False,
                "driver_name": None,
                "auth_confidence": 0.0,
                "max_similarity": 0.0,
            }
            return self._cached_result

        try:
            emb = extract_48d_embedding(landmarks)
            is_match, conf, max_sim = self.verify_embedding(emb)
        except Exception as e:
            LOG.debug("Error extracting embedding: %s", e)
            return self._cached_result

        if is_match:
            # Verified Authorized Owner (Zafar Ullah)
            self._unauthorized_elapsed = 0.0
            self._cached_result = {
                "auth_status": "AUTHORIZED",
                "ignition_unlocked": True,
                "driver_name": self.owner_name,
                "auth_confidence": conf,
                "max_similarity": max_sim,
            }
        else:
            # Unmatched / Potential Intruder
            self._unauthorized_elapsed += dt
            if self._unauthorized_elapsed >= 1.5:
                # Intruder Lockout threshold exceeded (1.5 seconds)
                self._cached_result = {
                    "auth_status": "UNAUTHORIZED",
                    "ignition_unlocked": False,
                    "driver_name": "UNKNOWN INTRUDER",
                    "auth_confidence": conf,
                    "max_similarity": max_sim,
                }
            else:
                # Grace period / scanning
                self._cached_result = {
                    "auth_status": "SCANNING",
                    "ignition_unlocked": False,
                    "driver_name": "SCANNING DRIVER...",
                    "auth_confidence": conf,
                    "max_similarity": max_sim,
                }

        return self._cached_result
