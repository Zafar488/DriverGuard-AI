"""
DriveGuard-AI — Multi-Angle Owner Face-ID Biometric Model Trainer
Extracts pose-invariant 3D facial geometric embeddings from owner reference photos in data/authorized_driver/,
performs synthetic perturbation & negative generation, and trains a calibrated biometric model.
"""

from __future__ import annotations

import glob
import logging
import os
from pathlib import Path
from typing import List, Tuple, Any

import cv2
import numpy as np
import pickle
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline

LOG = logging.getLogger("driveguard.train_owner_faceid")
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

# 10 Key Anatomical 3D Landmarks:
# 1: Nose Tip, 152: Chin, 33: Left Outer Eye, 263: Right Outer Eye,
# 133: Left Inner Eye, 362: Right Inner Eye, 61: Left Mouth Corner, 291: Right Mouth Corner,
# 234: Left Cheekbone (Zygomatic), 454: Right Cheekbone (Zygomatic)
KEY_LANDMARKS = [1, 152, 33, 263, 133, 362, 61, 291, 234, 454]


def extract_48d_embedding(landmarks: Any) -> np.ndarray:
    """
    Extract a 48-dimensional scale- and pose-invariant 3D geometric embedding.
    Comprises 45 normalized pairwise 3D Euclidean distances and 3 anatomical ratios.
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

    # Interocular distance for scale normalization (landmarks 33 and 263)
    iod = np.linalg.norm(pts[2] - pts[3])
    if iod < 1e-6:
        iod = 1.0

    # 45 pairwise distances normalized by iod
    pairs = []
    n = len(KEY_LANDMARKS)
    for i in range(n):
        for j in range(i + 1, n):
            dist = np.linalg.norm(pts[i] - pts[j]) / iod
            pairs.append(dist)

    # 3 Anatomical Craniofacial Ratios
    # 1. Lower face vs upper face ratio
    eyes_center = (pts[2] + pts[3]) / 2.0
    upper_face = np.linalg.norm(pts[0] - eyes_center) + 1e-6
    lower_face = np.linalg.norm(pts[0] - pts[1])
    ratio1 = lower_face / upper_face

    # 2. Eye span vs cheek span
    cheek_span = np.linalg.norm(pts[8] - pts[9]) + 1e-6
    ratio2 = iod / cheek_span

    # 3. Mouth width vs eye span
    mouth_width = np.linalg.norm(pts[6] - pts[7])
    ratio3 = mouth_width / (iod + 1e-6)

    emb = np.array(pairs + [ratio1, ratio2, ratio3], dtype=np.float32)
    norm = np.linalg.norm(emb)
    if norm > 1e-6:
        emb = emb / norm
    return emb


def train_owner_faceid_model(
    data_dir: Path | str | None = None,
    output_path: Path | str | None = None,
    owner_name: str = "Zafar Ullah",
) -> dict:
    """
    Trains and saves the biometric model artifact.
    """
    base_dir = Path(__file__).resolve().parent.parent.parent
    if data_dir is None:
        data_dir = base_dir / "data" / "authorized_driver"
    else:
        data_dir = Path(data_dir)

    if output_path is None:
        output_path = base_dir / "ai_models" / "trained_models" / "owner_face_biometric.pkl"
    else:
        output_path = Path(output_path)

    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Search for all image files (deduplicating case-insensitive matches)
    patterns = ["*.jpg", "*.jpeg", "*.png"]
    image_paths_set = set()
    for pat in patterns:
        image_paths_set.update(glob.glob(str(data_dir / pat)))
    image_paths = sorted(list(image_paths_set))

    if not image_paths:
        raise FileNotFoundError(f"No owner reference photos found in {data_dir}")

    LOG.info("Found %d unique owner reference images in %s", len(image_paths), data_dir)

    import mediapipe as mp
    mp_face_mesh = mp.solutions.face_mesh
    mesh = mp_face_mesh.FaceMesh(
        static_image_mode=True,
        max_num_faces=1,
        refine_landmarks=False,
        min_detection_confidence=0.20,
    )

    enrolled_prototypes: List[np.ndarray] = []
    processed_count = 0

    for img_path in sorted(image_paths):
        bgr = cv2.imread(img_path)
        if bgr is None:
            continue
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        res = mesh.process(rgb)
        if res.multi_face_landmarks:
            emb = extract_48d_embedding(res.multi_face_landmarks[0].landmark)
            enrolled_prototypes.append(emb)
            processed_count += 1
            LOG.info("Enrolled angle photo: %s (Emb norm=%.4f)", Path(img_path).name, np.linalg.norm(emb))
        else:
            LOG.warning("No face detected in reference photo: %s", Path(img_path).name)

    mesh.close()

    if not enrolled_prototypes:
        raise ValueError(f"Could not extract face mesh from any images in {data_dir}")

    prototypes_arr = np.array(enrolled_prototypes, dtype=np.float32)
    LOG.info("Successfully extracted %d multi-pose prototypes for owner '%s'", len(enrolled_prototypes), owner_name)

    # Data Augmentation for Positive Samples (~200 samples)
    np.random.seed(42)
    positives: List[np.ndarray] = []
    for proto in enrolled_prototypes:
        positives.append(proto)
        # Generate 18 synthetic perturbations per photo
        for _ in range(18):
            jitter = np.random.normal(0, 0.012, size=proto.shape).astype(np.float32)
            augmented = proto + jitter
            augmented /= np.linalg.norm(augmented)
            positives.append(augmented)

    # Generate Synthetic Impostor / Negative Samples (~500 samples)
    # Impostors have significantly different craniofacial landmark distance ratios
    negatives: List[np.ndarray] = []
    attempts = 0
    while len(negatives) < 500 and attempts < 5000:
        attempts += 1
        vec = np.random.uniform(0.05, 1.0, size=48).astype(np.float32)
        perturb_indices = np.random.choice(48, size=20, replace=False)
        vec[perturb_indices] *= np.random.uniform(0.1, 4.0, size=20)
        norm = np.linalg.norm(vec)
        if norm < 1e-6:
            continue
        vec /= norm
        sim_to_owner = np.max([float(np.dot(vec, p)) for p in enrolled_prototypes])
        if sim_to_owner < 0.88:
            negatives.append(vec)

    if len(negatives) < 100:
        # Fallback orthogonal negative vectors
        for _ in range(300):
            vec = np.random.normal(0, 1.0, size=48).astype(np.float32)
            vec /= np.linalg.norm(vec)
            negatives.append(vec)

    LOG.info("Dataset prepared: %d positive samples, %d negative impostor samples", len(positives), len(negatives))

    X = np.vstack([positives, negatives])
    y = np.array([1] * len(positives) + [0] * len(negatives), dtype=np.int32)

    # Train Calibrated Pipeline
    pipeline = Pipeline([
        ("scaler", StandardScaler()),
        ("clf", LogisticRegression(C=2.0, class_weight="balanced", max_iter=1000, random_state=42)),
    ])
    pipeline.fit(X, y)

    train_acc = pipeline.score(X, y)
    LOG.info("Classifier training completed. Accuracy: %.2f%%", train_acc * 100.0)

    # Package Artifact
    artifact = {
        "owner_name": owner_name,
        "enrolled_prototypes": prototypes_arr,
        "classifier": pipeline,
        "cosine_threshold": 0.90,
        "prob_threshold": 0.70,
        "embedding_dim": 48,
        "num_enrolled_images": len(enrolled_prototypes),
        "trained_samples_count": len(X),
    }

    with open(output_path, "wb") as f:
        pickle.dump(artifact, f)

    LOG.info("Biometric model saved successfully to %s", output_path)
    return artifact


if __name__ == "__main__":
    train_owner_faceid_model()
