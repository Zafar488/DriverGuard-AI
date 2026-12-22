import asyncio
import base64
import json
import random
import sys
import time
from datetime import datetime
from pathlib import Path
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
import cv2
import numpy as np

from app.engine.risk_fusion import RiskFusionEngine
from app.engine.telemetry_simulator import telemetry_engine
from app.engine.blackbox import blackbox_recorder

# Ensure project root is in path to access ai_models
PROJECT_ROOT = Path(__file__).resolve().parents[4]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    from ai_models.inference.detector import AIDriverInferenceService
    ai_inference_service = AIDriverInferenceService()
except Exception as _e:
    ai_inference_service = None

router = APIRouter()
ws_router = APIRouter()

class CockpitState(BaseModel):
    vehicle_id: str = "DG-001"
    perclos: float = 0.08
    eye_closure_seconds: float = 0.0
    blink_rate: float = 18.0
    is_yawning: bool = False
    yawn_duration: float = 0.0
    session_yawns: int = 1
    phone_detected: bool = False
    seatbelt_fastened: bool = True
    smoking_detected: bool = False
    reckless_detected: bool = False
    drowsiness_state: Optional[str] = "Awake"
    ear: Optional[float] = 0.31
    mar: Optional[float] = 0.20
    yaw: Optional[float] = 0.0
    pitch: Optional[float] = 0.0
    roll: Optional[float] = 0.0
    gaze_distracted: Optional[bool] = False
    gaze_duration: Optional[float] = 0.0
    face_box: Optional[list] = None
    left_eye_box: Optional[list] = None
    right_eye_box: Optional[list] = None
    mouth_box: Optional[list] = None
    auth_status: Optional[str] = "NO_FACE"
    ignition_unlocked: Optional[bool] = False
    driver_name: Optional[str] = None
    auth_confidence: Optional[float] = 0.0
    spoken_alert: Optional[Dict[str, Any]] = None

class FrameInferenceRequest(BaseModel):
    image_base64: str
    vehicle_id: Optional[str] = "DG-001"
    speed_kmh: Optional[float] = None

# Global in-memory cockpit live status
_current_cockpit_state = {
    "vehicle_id": "DG-001",
    "perclos": 0.08,
    "eye_closure_seconds": 0.0,
    "blink_rate": 18.0,
    "is_yawning": False,
    "yawn_duration": 0.0,
    "session_yawns": 1,
    "phone_detected": False,
    "seatbelt_fastened": True,
    "smoking_detected": False,
    "reckless_detected": False,
    "drowsiness_state": "Awake",
    "ear": 0.31,
    "mar": 0.20,
    "yaw": 0.0,
    "pitch": 0.0,
    "roll": 0.0,
    "gaze_distracted": False,
    "gaze_duration": 0.0,
    "face_box": None,
    "left_eye_box": None,
    "right_eye_box": None,
    "mouth_box": None,
    "auth_status": "NO_FACE",
    "ignition_unlocked": False,
    "driver_name": None,
    "auth_confidence": 0.0,
    "spoken_alert": None,
    "speed_kmh": 78.5,
    "acceleration_ms2": 0.12,
    "pattern_detected": "NORMAL"
}

@router.get("/cockpit/state")
def get_cockpit_state():
    telemetry = telemetry_engine.tick()
    fusion = RiskFusionEngine.calculate_risk(
        perclos=_current_cockpit_state["perclos"],
        eye_closure_seconds=_current_cockpit_state["eye_closure_seconds"],
        is_yawning=_current_cockpit_state["is_yawning"],
        yawn_duration=_current_cockpit_state["yawn_duration"],
        phone_detected=_current_cockpit_state["phone_detected"],
        seatbelt_fastened=_current_cockpit_state["seatbelt_fastened"],
        smoking_detected=_current_cockpit_state["smoking_detected"],
        reckless_detected=_current_cockpit_state["reckless_detected"],
        telemetry_anomaly=telemetry["pattern_detected"],
        gaze_distracted=_current_cockpit_state["gaze_distracted"],
        gaze_duration=_current_cockpit_state["gaze_duration"]
    )
    return {
        **_current_cockpit_state,
        "telemetry": telemetry,
        "risk_fusion": fusion
    }

@router.post("/cockpit/update")
def update_cockpit_state(payload: CockpitState):
    global _current_cockpit_state
    for k, v in payload.model_dump().items():
        _current_cockpit_state[k] = v
    return {"status": "UPDATED", "state": _current_cockpit_state}

@router.post("/cockpit/inject-anomaly")
def inject_anomaly(anomaly_type: str):
    telemetry_engine.inject_anomaly(anomaly_type)
    return {"status": "ANOMALY_INJECTED", "type": anomaly_type}

@router.post("/cockpit/infer-frame")
async def infer_frame(payload: FrameInferenceRequest):
    global _current_cockpit_state
    try:
        img_data = payload.image_base64
        if "," in img_data:
            img_data = img_data.split(",", 1)[1]
        raw_bytes = base64.b64decode(img_data)
        nparr = np.frombuffer(raw_bytes, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if frame is None:
            raise ValueError("Could not decode image frame")
    except Exception as e:
        return {"status": "ERROR", "message": f"Invalid image frame: {str(e)}"}

    ai_results = {}
    if ai_inference_service is not None:
        try:
            ai_results = ai_inference_service.process_frame(frame)
            for k in [
                "perclos", "eye_closure_seconds", "blink_rate", "is_yawning", "yawn_duration",
                "session_yawns", "phone_detected", "seatbelt_fastened", "smoking_detected",
                "reckless_detected", "drowsiness_state", "ear", "mar", "yaw", "pitch", "roll",
                "gaze_distracted", "gaze_duration", "face_box", "left_eye_box", "right_eye_box",
                "mouth_box", "auth_status", "ignition_unlocked", "driver_name", "auth_confidence",
                "spoken_alert"
            ]:
                if k in ai_results:
                    _current_cockpit_state[k] = ai_results[k]
        except Exception as e:
            ai_results = {"error": str(e)}

    # Feed frame to blackbox circular recorder
    try:
        blackbox_recorder.add_frame(frame, meta={
            "vehicle_id": payload.vehicle_id or _current_cockpit_state["vehicle_id"],
            "speed_kmh": payload.speed_kmh or _current_cockpit_state["speed_kmh"]
        })
    except Exception:
        pass

    telemetry = telemetry_engine.tick()
    fusion = RiskFusionEngine.calculate_risk(
        perclos=_current_cockpit_state["perclos"],
        eye_closure_seconds=_current_cockpit_state["eye_closure_seconds"],
        is_yawning=_current_cockpit_state["is_yawning"],
        yawn_duration=_current_cockpit_state["yawn_duration"],
        phone_detected=_current_cockpit_state["phone_detected"],
        seatbelt_fastened=_current_cockpit_state["seatbelt_fastened"],
        smoking_detected=_current_cockpit_state["smoking_detected"],
        reckless_detected=_current_cockpit_state["reckless_detected"],
        telemetry_anomaly=telemetry["pattern_detected"],
        gaze_distracted=_current_cockpit_state["gaze_distracted"],
        gaze_duration=_current_cockpit_state["gaze_duration"]
    )

    return {
        "status": "PROCESSED",
        "ai_inference": {k: v for k, v in ai_results.items() if k != "annotated_frame"},
        "cockpit_state": _current_cockpit_state,
        "telemetry": telemetry,
        "risk_fusion": fusion
    }

@router.post("/cockpit/train-owner-faceid")
def retrain_owner_faceid():
    """Retrain owner Face-ID biometric model from data/authorized_driver on demand."""
    try:
        from ai_models.training.train_owner_faceid import train_owner_faceid_model
        artifact = train_owner_faceid_model()
        if ai_inference_service is not None and hasattr(ai_inference_service, "_biometric_auth"):
            ai_inference_service._biometric_auth.load_model()
        return {
            "status": "SUCCESS",
            "message": f"Owner Face-ID retrained successfully for {artifact['owner_name']}",
            "enrolled_images": artifact["num_enrolled_images"],
            "samples_count": artifact["trained_samples_count"]
        }
    except Exception as e:
        return {"status": "ERROR", "message": str(e)}

@ws_router.websocket("/ws/cockpit")
async def cockpit_websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            try:
                msg = await asyncio.wait_for(websocket.receive_text(), timeout=0.05)
                data = json.loads(msg)
                action = data.get("action")
                if action == "INJECT_ANOMALY":
                    telemetry_engine.inject_anomaly(data.get("type", "SUDDEN_DECELERATION"))
                elif action == "UPDATE_STATE":
                    for k, v in data.get("state", {}).items():
                        if k in _current_cockpit_state:
                            _current_cockpit_state[k] = v
                elif action == "INFER_FRAME" and "image_base64" in data:
                    try:
                        img_str = data["image_base64"]
                        if "," in img_str:
                            img_str = img_str.split(",", 1)[1]
                        raw = base64.b64decode(img_str)
                        arr = np.frombuffer(raw, np.uint8)
                        f = cv2.imdecode(arr, cv2.IMREAD_COLOR)
                        if f is not None and ai_inference_service is not None:
                            res = ai_inference_service.process_frame(f)
                            for k in [
                                "perclos", "eye_closure_seconds", "blink_rate", "is_yawning", "yawn_duration",
                                "session_yawns", "phone_detected", "seatbelt_fastened", "smoking_detected",
                                "reckless_detected", "drowsiness_state", "ear", "mar", "yaw", "pitch", "roll",
                                "gaze_distracted", "gaze_duration", "face_box", "left_eye_box", "right_eye_box",
                                "mouth_box", "spoken_alert"
                            ]:
                                if k in res:
                                    _current_cockpit_state[k] = res[k]
                            blackbox_recorder.add_frame(f, meta={"vehicle_id": _current_cockpit_state["vehicle_id"], "speed_kmh": _current_cockpit_state["speed_kmh"]})
                    except Exception:
                        pass
            except asyncio.TimeoutError:
                pass

            telemetry = telemetry_engine.tick()
            fusion = RiskFusionEngine.calculate_risk(
                perclos=_current_cockpit_state["perclos"],
                eye_closure_seconds=_current_cockpit_state["eye_closure_seconds"],
                is_yawning=_current_cockpit_state["is_yawning"],
                yawn_duration=_current_cockpit_state["yawn_duration"],
                phone_detected=_current_cockpit_state["phone_detected"],
                seatbelt_fastened=_current_cockpit_state["seatbelt_fastened"],
                smoking_detected=_current_cockpit_state["smoking_detected"],
                reckless_detected=_current_cockpit_state["reckless_detected"],
                telemetry_anomaly=telemetry["pattern_detected"],
                gaze_distracted=_current_cockpit_state["gaze_distracted"],
                gaze_duration=_current_cockpit_state["gaze_duration"]
            )

            payload = {
                "type": "TELEMETRY_FRAME",
                "timestamp": datetime.utcnow().isoformat(),
                "cockpit": _current_cockpit_state,
                "telemetry": telemetry,
                "risk_fusion": fusion
            }

            await websocket.send_text(json.dumps(payload))
            await asyncio.sleep(0.5)
    except WebSocketDisconnect:
        pass
    except Exception:
        pass
