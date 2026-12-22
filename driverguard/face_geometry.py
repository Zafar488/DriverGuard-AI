from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Optional, Tuple, List
import cv2
import numpy as np

LOG = logging.getLogger("driveguard.face_geometry")

# Canonical 3D facial model points aligned to 2D image coordinates (X right, Y down, Z forward)
CANONICAL_3D_FACE_POINTS = np.array([
    (0.0, 0.0, 0.0),          # Nose tip (landmark 1)
    (0.0, 330.0, -65.0),      # Chin (landmark 152)
    (-225.0, -170.0, -135.0), # Left eye outer corner (landmark 33)
    (225.0, -170.0, -135.0),  # Right eye outer corner (landmark 263)
    (-150.0, 150.0, -125.0),  # Left mouth corner (landmark 61)
    (150.0, 150.0, -125.0),   # Right mouth corner (landmark 291)
], dtype=np.float64)

# MediaPipe landmark indices
LEFT_EYE_INDICES = [33, 160, 158, 133, 153, 144]
RIGHT_EYE_INDICES = [362, 385, 387, 263, 373, 380]
MOUTH_INNER_TOP = 13
MOUTH_INNER_BOTTOM = 14
MOUTH_CORNER_LEFT = 78
MOUTH_CORNER_RIGHT = 308
MOUTH_ALL_INDICES = [61, 291, 0, 17, 78, 308, 13, 14, 82, 87, 312, 317]


@dataclass
class FaceGeometryResult:
    has_face: bool = False
    ear: float = 0.31
    left_ear: float = 0.31
    right_ear: float = 0.31
    is_eye_closed: bool = False
    mar: float = 0.20
    is_yawning: bool = False
    yaw: float = 0.0
    pitch: float = 0.0
    roll: float = 0.0
    is_gaze_distracted: bool = False
    face_box: Optional[List[float]] = None      # [x, y, w, h] normalized 0..1
    left_eye_box: Optional[List[float]] = None  # [x, y, w, h] normalized 0..1
    right_eye_box: Optional[List[float]] = None # [x, y, w, h] normalized 0..1
    mouth_box: Optional[List[float]] = None     # [x, y, w, h] normalized 0..1
    landmarks: Optional[Any] = None


class FaceGeometryAnalyzer:
    """
    High-precision face geometry analyzer utilizing MediaPipe Face Mesh
    for sub-pixel EAR, MAR, solvePnP 3D head pose and landmark bounding boxes.
    """

    def __init__(
        self,
        ear_threshold: float = 0.20,
        mar_threshold: float = 0.50,
        yaw_threshold: float = 22.0,
        pitch_threshold: float = 18.0,
    ) -> None:
        self.ear_threshold = ear_threshold
        self.mar_threshold = mar_threshold
        self.yaw_threshold = yaw_threshold
        self.pitch_threshold = pitch_threshold
        self._face_mesh = None
        self._init_mediapipe()

    def _init_mediapipe(self) -> None:
        try:
            import mediapipe as mp
            if hasattr(mp, "solutions") and hasattr(mp.solutions, "face_mesh"):
                self._face_mesh = mp.solutions.face_mesh.FaceMesh(
                    static_image_mode=False,
                    max_num_faces=1,
                    refine_landmarks=True,
                    min_detection_confidence=0.45,
                    min_tracking_confidence=0.45,
                )
                LOG.info("MediaPipe FaceMesh initialized successfully.")
            else:
                LOG.warning("MediaPipe has no solutions.face_mesh module.")
        except Exception as e:
            LOG.warning("Could not initialize MediaPipe FaceMesh: %s", e)

    @staticmethod
    def _calc_ear(landmarks, indices: List[int], w: int, h: int) -> float:
        pts = np.array([[landmarks[idx].x * w, landmarks[idx].y * h] for idx in indices], dtype=np.float64)
        p1, p2, p3, p4, p5, p6 = pts
        v1 = np.linalg.norm(p2 - p6)
        v2 = np.linalg.norm(p3 - p5)
        horiz = np.linalg.norm(p1 - p4)
        if horiz < 1e-6:
            return 0.0
        return float((v1 + v2) / (2.0 * horiz))

    @staticmethod
    def _calc_mar(landmarks, w: int, h: int) -> float:
        top = np.array([landmarks[MOUTH_INNER_TOP].x * w, landmarks[MOUTH_INNER_TOP].y * h], dtype=np.float64)
        bottom = np.array([landmarks[MOUTH_INNER_BOTTOM].x * w, landmarks[MOUTH_INNER_BOTTOM].y * h], dtype=np.float64)
        left = np.array([landmarks[MOUTH_CORNER_LEFT].x * w, landmarks[MOUTH_CORNER_LEFT].y * h], dtype=np.float64)
        right = np.array([landmarks[MOUTH_CORNER_RIGHT].x * w, landmarks[MOUTH_CORNER_RIGHT].y * h], dtype=np.float64)
        vert = np.linalg.norm(top - bottom)
        horiz = np.linalg.norm(left - right)
        if horiz < 1e-6:
            return 0.0
        return float(vert / horiz)

    @staticmethod
    def _calc_head_pose(landmarks, w: int, h: int) -> Tuple[float, float, float]:
        image_points = np.array([
            (landmarks[1].x * w, landmarks[1].y * h),
            (landmarks[152].x * w, landmarks[152].y * h),
            (landmarks[33].x * w, landmarks[33].y * h),
            (landmarks[263].x * w, landmarks[263].y * h),
            (landmarks[61].x * w, landmarks[61].y * h),
            (landmarks[291].x * w, landmarks[291].y * h),
        ], dtype=np.float64)

        focal_length = float(w)
        center = (float(w) / 2.0, float(h) / 2.0)
        cam_matrix = np.array([
            [focal_length, 0.0, center[0]],
            [0.0, focal_length, center[1]],
            [0.0, 0.0, 1.0],
        ], dtype=np.float64)
        dist_coeffs = np.zeros((4, 1), dtype=np.float64)

        success, rvec, _ = cv2.solvePnP(
            CANONICAL_3D_FACE_POINTS,
            image_points,
            cam_matrix,
            dist_coeffs,
            flags=cv2.SOLVEPNP_ITERATIVE,
        )
        if not success:
            return 0.0, 0.0, 0.0

        rmat, _ = cv2.Rodrigues(rvec)
        angles, _, _, _, _, _ = cv2.RQDecomp3x3(rmat)
        pitch, yaw, roll = float(angles[0]), float(angles[1]), float(angles[2])
        return round(yaw, 1), round(pitch, 1), round(roll, 1)

    @staticmethod
    def _get_bbox(landmarks, indices: List[int], w: int, h: int, pad_ratio: float = 0.15) -> List[float]:
        xs = [landmarks[idx].x for idx in indices]
        ys = [landmarks[idx].y for idx in indices]
        x_min, x_max = min(xs), max(xs)
        y_min, y_max = min(ys), max(ys)
        box_w = x_max - x_min
        box_h = y_max - y_min
        pad_x = box_w * pad_ratio
        pad_y = box_h * pad_ratio

        x1 = max(0.0, x_min - pad_x)
        y1 = max(0.0, y_min - pad_y)
        x2 = min(1.0, x_max + pad_x)
        y2 = min(1.0, y_max + pad_y)

        return [round(x1, 4), round(y1, 4), round(x2 - x1, 4), round(y2 - y1, 4)]

    def analyze(self, frame: np.ndarray) -> FaceGeometryResult:
        """
        Analyze a BGR image frame and calculate real biometric geometric metrics.
        """
        if self._face_mesh is None or frame is None:
            return FaceGeometryResult()

        h, w = frame.shape[:2]
        if h == 0 or w == 0:
            return FaceGeometryResult()

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        try:
            results = self._face_mesh.process(rgb)
        except Exception as e:
            LOG.debug("FaceMesh processing exception: %s", e)
            return FaceGeometryResult()

        if not results.multi_face_landmarks:
            return FaceGeometryResult(has_face=False)

        lms = results.multi_face_landmarks[0].landmark

        # 1. EAR Calculations
        left_ear = self._calc_ear(lms, LEFT_EYE_INDICES, w, h)
        right_ear = self._calc_ear(lms, RIGHT_EYE_INDICES, w, h)
        avg_ear = (left_ear + right_ear) / 2.0
        is_eye_closed = avg_ear < self.ear_threshold

        # 2. MAR Calculation
        mar = self._calc_mar(lms, w, h)
        is_yawning = mar >= self.mar_threshold

        # 3. Head Pose & Gaze
        yaw, pitch, roll = self._calc_head_pose(lms, w, h)
        is_gaze_distracted = abs(yaw) > self.yaw_threshold or abs(pitch) > self.pitch_threshold

        # 4. Normalized Bounding Boxes
        all_indices = list(range(len(lms)))
        face_box = self._get_bbox(lms, all_indices, w, h, pad_ratio=0.08)
        left_eye_box = self._get_bbox(lms, LEFT_EYE_INDICES, w, h, pad_ratio=0.35)
        right_eye_box = self._get_bbox(lms, RIGHT_EYE_INDICES, w, h, pad_ratio=0.35)
        mouth_box = self._get_bbox(lms, MOUTH_ALL_INDICES, w, h, pad_ratio=0.20)

        return FaceGeometryResult(
            has_face=True,
            ear=round(avg_ear, 3),
            left_ear=round(left_ear, 3),
            right_ear=round(right_ear, 3),
            is_eye_closed=is_eye_closed,
            mar=round(mar, 3),
            is_yawning=is_yawning,
            yaw=yaw,
            pitch=pitch,
            roll=roll,
            is_gaze_distracted=is_gaze_distracted,
            face_box=face_box,
            left_eye_box=left_eye_box,
            right_eye_box=right_eye_box,
            mouth_box=mouth_box,
            landmarks=lms,
        )
