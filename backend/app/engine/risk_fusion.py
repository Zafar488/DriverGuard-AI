from typing import Dict, Any, List, Optional
from datetime import datetime

class RiskFusionEngine:
    """
    DriveGuard Fused Risk Engine (0 - 100)
    Deterministic Multi-Sensor Safety Fusion:
      - Continuous Eye Closure Duration (s) [3.0s Fatal Critical Rule]
      - Rolling PERCLOS (Percentage of Eye Closure over 60s)
      - Yawn Detection & Duration [3.0s Rule]
      - Head Pose Gaze Distraction [3.0s Looking Away Rule]
      - In-Cabin Distraction (Autonomous Phone Detection, Seatbelt, Smoking, Reckless Posture)
      - Vehicle Telemetry Anomalies (Deceleration, Hard Braking, Erratic Speed)
    """

    @staticmethod
    def calculate_risk(
        perclos: float = 0.0,
        eye_closure_seconds: float = 0.0,
        is_yawning: bool = False,
        yawn_duration: float = 0.0,
        phone_detected: bool = False,
        seatbelt_fastened: bool = True,
        smoking_detected: bool = False,
        reckless_detected: bool = False,
        telemetry_anomaly: str = "NORMAL",
        gaze_distracted: bool = False,
        gaze_duration: float = 0.0,
    ) -> Dict[str, Any]:
        risk_score = 0.0
        alerts: List[Dict[str, str]] = []
        is_critical = False

        # RULE 1: Continuous Eye Closure (Primary Fatal Risk)
        if eye_closure_seconds >= 3.0:
            risk_score = max(risk_score + 65.0, 95.0)
            is_critical = True
            alerts.append({
                "type": "DROWSY",
                "severity": "CRITICAL",
                "message": "CRITICAL DANGER: Continuous eye closure >= 3.0s detected! Wake up!",
                "audio_cue": "alert_drowsy",
                "spoken_urdu": "Aap gaari chala rahay hain, apni aankhein khol kar rakhein! Wake up, open your eyes!"
            })
        elif eye_closure_seconds >= 1.5:
            risk_score += 35.0
            alerts.append({
                "type": "DROWSY",
                "severity": "WARN",
                "message": "Warning: Eyes closed for > 1.5s.",
                "audio_cue": None,
                "spoken_urdu": None
            })

        # RULE 4: Head Pose / Gaze Distraction (3-Second Looking Away Rule)
        if gaze_distracted and gaze_duration >= 3.0:
            risk_score += 35.0
            alerts.append({
                "type": "GAZE_DISTRACTION",
                "severity": "HIGH",
                "message": "Distracted driving: Driver looking away from road for >= 3.0s!",
                "audio_cue": "alert_gaze",
                "spoken_urdu": "Seedha dekhein, aap gaari chala rahay hain! Please look straight and focus on the road!"
            })
        elif gaze_distracted and gaze_duration >= 1.5:
            risk_score += 15.0

        # RULE 3: Instant Autonomous Mobile Phone Detection
        if phone_detected:
            risk_score += 35.0
            alerts.append({
                "type": "PHONE",
                "severity": "HIGH",
                "message": "Driver mobile phone usage detected in cabin!",
                "audio_cue": "alert_phone",
                "spoken_urdu": "Aap gaari chala rahay hain, mobile phone use na karein! Do not use your mobile phone while driving!"
            })

        # RULE 2: Mouth Open / Drowsiness Yawn (3-Second Rule)
        if is_yawning:
            if yawn_duration >= 3.0:
                risk_score += 30.0
                alerts.append({
                    "type": "YAWN",
                    "severity": "WARN",
                    "message": "Prolonged yawn (>= 3.0s) indicating fatigue!",
                    "audio_cue": "alert_yawn",
                    "spoken_urdu": "Jaag jao, aap ko neend aa rahi hai! Wake up, drowsiness detected!"
                })
            else:
                yawn_weight = min(20.0, 10.0 + (yawn_duration * 3.0))
                risk_score += yawn_weight
                alerts.append({
                    "type": "YAWN",
                    "severity": "INFO",
                    "message": f"Yawning detected ({yawn_duration:.1f}s).",
                    "audio_cue": None,
                    "spoken_urdu": None
                })

        # 2. PERCLOS (Rolling 60s eye closure ratio, expected 0.0 - 1.0)
        norm_perclos = perclos if perclos <= 1.0 else (perclos / 100.0)
        if norm_perclos > 0.30:
            risk_score += 30.0
            if not any(a["type"] == "DROWSY" for a in alerts):
                alerts.append({
                    "type": "PERCLOS_HIGH",
                    "severity": "HIGH",
                    "message": f"Excessive PERCLOS fatigue metric ({(norm_perclos * 100):.1f}%).",
                    "audio_cue": None,
                    "spoken_urdu": None
                })
        elif norm_perclos > 0.15:
            risk_score += 15.0

        # Cabin Violations (Seatbelt, Smoking, Reckless Posture)
        if not seatbelt_fastened:
            risk_score += 25.0
            alerts.append({
                "type": "SEATBELT",
                "severity": "HIGH",
                "message": "Seatbelt unfastened!",
                "audio_cue": "alert_seatbelt",
                "spoken_urdu": "Please fasten your seatbelt. Seatbelt bandhein!"
            })

        if smoking_detected:
            risk_score += 15.0
            alerts.append({
                "type": "SMOKING",
                "severity": "WARN",
                "message": "Driver smoking distraction detected.",
                "audio_cue": "alert_gaze",
                "spoken_urdu": "Please focus on the road ahead. Samne dekhein!"
            })

        if reckless_detected:
            risk_score += 35.0
            alerts.append({
                "type": "RECKLESS",
                "severity": "CRITICAL",
                "message": "Reckless / erratic posture detected!",
                "audio_cue": "alert_reckless",
                "spoken_urdu": "Warning! Reckless driving behavior detected!"
            })

        # Vehicle Telemetry Anomaly
        if telemetry_anomaly == "SUDDEN_DECELERATION":
            risk_score += 30.0
            alerts.append({
                "type": "CRASH_SENSE",
                "severity": "HIGH",
                "message": "Sudden emergency deceleration (hard braking <= -4.5 m/s²).",
                "audio_cue": "alert_reckless",
                "spoken_urdu": "Emergency braking detected!"
            })
        elif telemetry_anomaly == "SUDDEN_ACCELERATION":
            risk_score += 20.0
        elif telemetry_anomaly in ["ERRATIC_SPEED_FLUCTUATION", "HIGH_SPEED_DRIFT"]:
            risk_score += 28.0
            alerts.append({
                "type": "TELEMETRY_ANOMALY",
                "severity": "HIGH",
                "message": f"Telemetry anomaly: {telemetry_anomaly}",
                "audio_cue": "alert_reckless",
                "spoken_urdu": "Stabilize vehicle control!"
            })

        # RULE 5: Normal Driving Convergence
        # If no severe factors are active, baseline score remains low (<30)
        fused_score = min(100.0, round(risk_score, 1))

        # Risk level determination
        if fused_score >= 80.0 or is_critical:
            level = "CRITICAL DANGER"
            color = "#ef4444" # red-500
        elif fused_score >= 60.0:
            level = "WARNING"
            color = "#f97316" # orange-500
        elif fused_score >= 30.0:
            level = "ATTENTION REQUIRED"
            color = "#eab308" # yellow-500
        else:
            level = "NORMAL"
            color = "#10b981" # emerald-500

        return {
            "score": fused_score,
            "level": level,
            "color": color,
            "is_critical": is_critical or fused_score >= 80.0,
            "alerts": alerts,
            "timestamp": datetime.utcnow().isoformat()
        }
