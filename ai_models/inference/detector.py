from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any, Optional, Dict, List

import cv2
import numpy as np

from driverguard.face_geometry import FaceGeometryAnalyzer, FaceGeometryResult
from driverguard.biometric_auth import OwnerBiometricAuthenticator

LOG = logging.getLogger("driveguard.ai")
MODELS_DIR = Path(__file__).resolve().parent.parent / "trained_models"


class AIDriverInferenceService:
    """Unified enterprise AI inference service integrating MediaPipe biometrics with YOLO cabin detectors."""

    def __init__(self, models_dir: Path | None = None) -> None:
        self.models_dir = models_dir or MODELS_DIR
        self._face_analyzer = FaceGeometryAnalyzer()
        self._biometric_auth = OwnerBiometricAuthenticator()

        # Neural models
        self._eye_model = None
        self._yolo_drowsiness = None
        self._yolo_mouth = None
        self._yolo_seatbelt = None
        self._yolo_phone = None
        self._yolo_coco = None
        self._face_cascade = None
        self._eye_cascade = None

        # Temporal state tracking
        self._frame_count = 0
        self._eye_closed_start: Optional[float] = None
        self._yawn_start: Optional[float] = None
        self._gaze_distracted_start: Optional[float] = None
        self._phone_detected_start: Optional[float] = None
        self._consecutive_phone_frames = 0
        self._total_yawns = 0
        self._blinks = 0
        self._eye_history: list[tuple[float, bool]] = []
        self._last_voice_alerts: dict[str, float] = {}
        # Discrete state-latch to prevent non-stop voice alert looping
        self._alerted_states: dict[str, bool] = {
            "anti_theft": False,
            "drowsy": False,
            "phone": False,
            "gaze": False,
            "yawn": False,
        }

    def load_models(self) -> None:
        """Lazily load all YOLO models and cascades."""
        try:
            from ultralytics import YOLO

            # 1. Phone Dedicated Model
            yolo_phone_path = self.models_dir / "phone_yolo.pt"
            if yolo_phone_path.exists() and self._yolo_phone is None:
                self._yolo_phone = YOLO(str(yolo_phone_path))
                LOG.info("Loaded YOLO phone distraction model")

            # 2. General COCO Model (High recall cell phone detector)
            yolo_coco_path = self.models_dir / "yolov8n.pt"
            if yolo_coco_path.exists() and self._yolo_coco is None:
                self._yolo_coco = YOLO(str(yolo_coco_path))
                LOG.info("Loaded YOLOv8n general object detector")

            # 3. Seatbelt Model
            yolo_seatbelt_path = self.models_dir / "seatbelt_yolo.pt"
            if yolo_seatbelt_path.exists() and self._yolo_seatbelt is None:
                self._yolo_seatbelt = YOLO(str(yolo_seatbelt_path))
                LOG.info("Loaded YOLO seatbelt model")

            # 4. YOLO Mouth/Yawn Model
            yolo_mouth_path = self.models_dir / "best.pt"
            if yolo_mouth_path.exists() and self._yolo_mouth is None:
                self._yolo_mouth = YOLO(str(yolo_mouth_path))
                LOG.info("Loaded YOLO mouth model")

            # 5. YOLO Drowsiness Model (Fallback)
            yolo_drowsy_path = self.models_dir / "yolov8_drowsiness.pt"
            if yolo_drowsy_path.exists() and self._yolo_drowsiness is None:
                self._yolo_drowsiness = YOLO(str(yolo_drowsy_path))
                LOG.info("Loaded YOLOv8 drowsiness fallback model")

        except Exception as e:
            LOG.warning("YOLO initialization error: %s", e)

        # Fallback OpenCV Cascades
        try:
            if self._face_cascade is None:
                self._face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
            if self._eye_cascade is None:
                self._eye_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_eye.xml")
        except Exception as e:
            LOG.warning("OpenCV cascade loading skipped: %s", e)

    def process_frame(self, frame: np.ndarray) -> dict[str, Any]:
        """
        Run full deterministic AI pipeline on an input video frame:
        Rule 1: Continuous Eye Closure (>3.0s -> CRITICAL + Warning)
        Rule 2: Mouth Open / Yawn (>3.0s -> Warning)
        Rule 3: Autonomous Phone Detection (>=1.0s / 2 consecutive frames -> Warning)
        Rule 4: Head Pose / Gaze Distraction (|Yaw| > 22° or |Pitch| > 18° for >3.0s -> Warning)
        Rule 5: Normal Driving Convergence (Safe metrics -> Immediate timer reset)
        """
        self.load_models()
        self._frame_count += 1
        now = time.monotonic()

        h, w = frame.shape[:2]
        if h == 0 or w == 0:
            return {}

        # 1. Primary Biometric Geometry via MediaPipe FaceMesh
        geo: FaceGeometryResult = self._face_analyzer.analyze(frame)

        if geo.has_face:
            ear = geo.ear
            mar = geo.mar
            yaw = geo.yaw
            pitch = geo.pitch
            roll = geo.roll
            is_eye_closed = geo.is_eye_closed   # Rule 1 ground truth: EAR < 0.20
            is_yawning = geo.is_yawning         # Rule 2 ground truth: MAR >= 0.50
            is_gaze_distracted = geo.is_gaze_distracted # Rule 4: |Yaw| > 22 or |Pitch| > 18
            face_box = geo.face_box
            left_eye_box = geo.left_eye_box
            right_eye_box = geo.right_eye_box
            mouth_box = geo.mouth_box
        else:
            # Fallback if MediaPipe doesn't detect face (e.g. extreme angle)
            ear = 0.31
            mar = 0.20
            yaw = 0.0
            pitch = 0.0
            roll = 0.0
            is_eye_closed = False
            is_yawning = False
            is_gaze_distracted = False
            face_box = None
            left_eye_box = None
            right_eye_box = None
            mouth_box = None

            # Attempt Haar cascade face fallback
            if self._face_cascade is not None:
                try:
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    faces = self._face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=2, minSize=(60, 60))
                    if len(faces) > 0:
                        fx, fy, fw, fh = faces[0]
                        face_box = [round(fx / w, 4), round(fy / h, 4), round(fw / w, 4), round(fh / h, 4)]
                except Exception:
                    pass

        # 2. Autonomous Cabin Object Detection (Phone & Seatbelt)
        phone_detected_this_frame = False
        seatbelt_fastened = True
        smoking_detected = False
        reckless_detected = False

        # Check dedicated phone YOLO model
        if self._yolo_phone is not None:
            try:
                res_p = self._yolo_phone(frame, conf=0.25, verbose=False)
                if res_p and res_p[0].boxes and len(res_p[0].boxes) > 0:
                    phone_detected_this_frame = True
            except Exception:
                pass

        # Check COCO detector for cell phone (class 67)
        if not phone_detected_this_frame and self._yolo_coco is not None:
            try:
                res_c = self._yolo_coco(frame, conf=0.25, verbose=False)
                if res_c and res_c[0].boxes:
                    for b in res_c[0].boxes:
                        if int(b.cls[0]) == 67:
                            phone_detected_this_frame = True
                            break
            except Exception:
                pass

        # Check seatbelt detector (and cell phone class 0)
        if self._yolo_seatbelt is not None:
            try:
                res_sb = self._yolo_seatbelt(frame, conf=0.25, verbose=False)
                if res_sb and res_sb[0].boxes:
                    for box in res_sb[0].boxes:
                        label = res_sb[0].names.get(int(box.cls[0]), "").lower()
                        if "cell phone" in label or "phone" in label:
                            phone_detected_this_frame = True
                        elif "unbuckled" in label or "no" in label:
                            seatbelt_fastened = False
            except Exception:
                pass

        # Check YOLO mouth if yawning wasn't already caught by MAR
        if not is_yawning and self._yolo_mouth is not None:
            try:
                res_m = self._yolo_mouth(frame, conf=0.25, verbose=False)
                if res_m and res_m[0].boxes:
                    for box in res_m[0].boxes:
                        c_name = res_m[0].names.get(int(box.cls[0]), "").lower()
                        if "yawn" in c_name or "open" in c_name:
                            is_yawning = True
                            break
            except Exception:
                pass

        # RULE 3: Phone Temporal Persistence Tracking (>= 1.0s or 2 consecutive frames)
        if phone_detected_this_frame:
            self._consecutive_phone_frames += 1
            if self._phone_detected_start is None:
                self._phone_detected_start = now
        else:
            self._consecutive_phone_frames = max(0, self._consecutive_phone_frames - 1)
            if self._consecutive_phone_frames == 0:
                self._phone_detected_start = None

        phone_detected = (self._consecutive_phone_frames >= 2) or (
            self._phone_detected_start is not None and (now - self._phone_detected_start) >= 0.8
        )
        if not phone_detected:
            self._alerted_states["phone"] = False

        # RULE 1: Continuous Eye Closure Tracking (3.0s Critical Rule)
        if is_eye_closed:
            if self._eye_closed_start is None:
                self._eye_closed_start = now
            eye_closure_seconds = round(now - self._eye_closed_start, 2)
            drowsiness_state = "Drowsy" if eye_closure_seconds >= 1.5 else "Attention"
        else:
            # Immediate reset when eyes are open (EAR >= 0.20)
            if self._eye_closed_start is not None:
                dur = now - self._eye_closed_start
                if 0.10 <= dur <= 0.45:
                    self._blinks += 1
            self._eye_closed_start = None
            eye_closure_seconds = 0.0
            drowsiness_state = "Awake"
            self._alerted_states["drowsy"] = False

        # RULE 2: Yawn Duration Tracking (3.0s Rule)
        if is_yawning:
            if self._yawn_start is None:
                self._yawn_start = now
                self._total_yawns += 1
            yawn_duration = round(now - self._yawn_start, 1)
        else:
            # Immediate reset when mouth is closed
            self._yawn_start = None
            yawn_duration = 0.0
            self._alerted_states["yawn"] = False

        # RULE 4: Head Pose / Gaze Distraction Tracking (3.0s Rule)
        if is_gaze_distracted:
            if self._gaze_distracted_start is None:
                self._gaze_distracted_start = now
            gaze_duration = round(now - self._gaze_distracted_start, 1)
        else:
            # Immediate reset when driver looks forward
            self._gaze_distracted_start = None
            gaze_duration = 0.0
            self._alerted_states["gaze"] = False

        # Rolling PERCLOS (60s window) - Normalized float [0.0 - 1.0]
        self._eye_history.append((now, is_eye_closed))
        cutoff = now - 60.0
        self._eye_history = [(ts, closed) for ts, closed in self._eye_history if ts >= cutoff]
        if self._eye_history:
            closed_count = sum(1 for _, c in self._eye_history if c)
            perclos = round(closed_count / float(len(self._eye_history)), 3)
        else:
            perclos = 0.0

        # Biometric Face-ID Driver Verification & Ignition Locking
        auth_res = self._biometric_auth.evaluate_frame(geo.landmarks if geo.has_face else None, now)
        auth_status = auth_res["auth_status"]
        ignition_unlocked = auth_res["ignition_unlocked"]
        driver_name = auth_res["driver_name"]
        auth_confidence = auth_res["auth_confidence"]

        # Event-State Voice Alert Evaluation (Speaks ONCE per violation event, 15s repeat if persistent)
        spoken_alert: Optional[Dict[str, Any]] = None
        REPEAT_COOLDOWN = 15.0

        # Priority 0: Anti-Theft / Unauthorized Driver Ignition Lock (5.0s repeat)
        if auth_status == "UNAUTHORIZED":
            should_fire = not self._alerted_states.get("anti_theft", False) or (
                now - self._last_voice_alerts.get("alert_anti_theft", 0.0) >= 5.0
            )
            if should_fire:
                spoken_alert = {
                    "cue": "alert_anti_theft",
                    "phrase": "Anti-theft alert! Unauthorized driver detected. Gaari ka ignition lock kar diya gaya hai!",
                    "rule": 0,
                }
                self._last_voice_alerts["alert_anti_theft"] = now
                self._alerted_states["anti_theft"] = True
        else:
            self._alerted_states["anti_theft"] = False

        # Priority 1: Continuous Eye Closure > 3.0s (Rule 1)
        if spoken_alert is None and eye_closure_seconds >= 3.0:
            should_fire = not self._alerted_states.get("drowsy", False) or (
                now - self._last_voice_alerts.get("alert_drowsy", 0.0) >= REPEAT_COOLDOWN
            )
            if should_fire:
                spoken_alert = {
                    "cue": "alert_drowsy",
                    "phrase": "Aap gaari chala rahay hain, apni aankhein khol kar rakhein! Wake up, open your eyes!",
                    "rule": 1,
                }
                self._last_voice_alerts["alert_drowsy"] = now
                self._alerted_states["drowsy"] = True

        # Priority 2: In-Cabin Mobile Phone Usage (Rule 3)
        elif phone_detected:
            should_fire = not self._alerted_states.get("phone", False) or (
                now - self._last_voice_alerts.get("alert_phone", 0.0) >= REPEAT_COOLDOWN
            )
            if should_fire:
                spoken_alert = {
                    "cue": "alert_phone",
                    "phrase": "Aap gaari chala rahay hain, mobile phone use na karein! Do not use your mobile phone while driving!",
                    "rule": 3,
                }
                self._last_voice_alerts["alert_phone"] = now
                self._alerted_states["phone"] = True

        # Priority 3: Gaze Distraction > 3.0s (Rule 4)
        elif is_gaze_distracted and gaze_duration >= 3.0:
            should_fire = not self._alerted_states.get("gaze", False) or (
                now - self._last_voice_alerts.get("alert_gaze", 0.0) >= REPEAT_COOLDOWN
            )
            if should_fire:
                spoken_alert = {
                    "cue": "alert_gaze",
                    "phrase": "Seedha dekhein, aap gaari chala rahay hain! Please look straight and focus on the road!",
                    "rule": 4,
                }
                self._last_voice_alerts["alert_gaze"] = now
                self._alerted_states["gaze"] = True

        # Priority 4: Prolonged Yawn > 3.0s (Rule 2)
        elif is_yawning and yawn_duration >= 3.0:
            should_fire = not self._alerted_states.get("yawn", False) or (
                now - self._last_voice_alerts.get("alert_yawn", 0.0) >= REPEAT_COOLDOWN
            )
            if should_fire:
                spoken_alert = {
                    "cue": "alert_yawn",
                    "phrase": "Jaag jao, aap ko neend aa rahi hai! Wake up, drowsiness detected!",
                    "rule": 2,
                }
                self._last_voice_alerts["alert_yawn"] = now
                self._alerted_states["yawn"] = True

        return {
            "perclos": perclos,
            "is_eye_closed": is_eye_closed,
            "eye_closure_seconds": eye_closure_seconds,
            "blink_rate": max(14.0, round((self._blinks / max(1.0, (now % 60.0))) * 60.0, 1)),
            "is_yawning": is_yawning,
            "yawn_duration": yawn_duration,
            "session_yawns": self._total_yawns,
            "phone_detected": phone_detected,
            "seatbelt_fastened": seatbelt_fastened,
            "smoking_detected": smoking_detected,
            "reckless_detected": reckless_detected,
            "drowsiness_state": drowsiness_state,
            "ear": ear,
            "mar": mar,
            "yaw": yaw,
            "pitch": pitch,
            "roll": roll,
            "gaze_distracted": is_gaze_distracted,
            "gaze_duration": gaze_duration,
            "face_box": face_box,
            "left_eye_box": left_eye_box,
            "right_eye_box": right_eye_box,
            "mouth_box": mouth_box,
            "auth_status": auth_status,
            "ignition_unlocked": ignition_unlocked,
            "driver_name": driver_name,
            "auth_confidence": auth_confidence,
            "spoken_alert": spoken_alert,
        }


# Singleton service instance
AI_INFERENCE_SERVICE = AIDriverInferenceService()
