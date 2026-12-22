import math
import time
import random
from typing import Dict, Any, List
from datetime import datetime

class TelemetrySimulator:
    """
    CrashSense Vehicle Telemetry Engine & Anomaly Detector.
    Tracks speed (km/h), acceleration (m/s²), steering angle (°).
    Detects:
      - SUDDEN_DECELERATION (<= -4.5 m/s²)
      - SUDDEN_ACCELERATION (>= 3.8 m/s²)
      - ERRATIC_SPEED_FLUCTUATION
      - HIGH_SPEED_DRIFT
    """

    def __init__(self, vehicle_id: str = "DG-001"):
        self.vehicle_id = vehicle_id
        self.current_speed = 78.0 # km/h
        self.current_accel = 0.1 # m/s²
        self.current_steering = 0.5 # deg
        self.history: List[Dict[str, Any]] = []
        self.anomaly_queue: List[str] = []
        self._seed_initial_history()

    def _seed_initial_history(self):
        now = time.time()
        for i in range(30, 0, -1):
            t = now - i * 1.5
            s = 75.0 + math.sin(i * 0.3) * 8.0 + random.uniform(-1.5, 1.5)
            a = math.cos(i * 0.3) * 0.8 + random.uniform(-0.2, 0.2)
            pattern = "NORMAL"
            if i == 14:
                a = -4.8
                s -= 12.0
                pattern = "SUDDEN_DECELERATION"
            elif i == 8:
                a = 4.1
                s += 10.0
                pattern = "SUDDEN_ACCELERATION"

            self.history.append({
                "time": datetime.fromtimestamp(t).strftime("%H:%M:%S"),
                "speed_kmh": round(s, 1),
                "acceleration_ms2": round(a, 2),
                "steering_angle": round(random.uniform(-3.0, 3.0), 1),
                "pattern_detected": pattern
            })

    def inject_anomaly(self, anomaly_type: str):
        self.anomaly_queue.append(anomaly_type)

    def tick(self) -> Dict[str, Any]:
        """Generates next telemetry reading and classifies anomalies."""
        pattern = "NORMAL"

        if self.anomaly_queue:
            target_anomaly = self.anomaly_queue.pop(0)
            if target_anomaly == "SUDDEN_DECELERATION":
                self.current_accel = random.uniform(-5.8, -4.6)
                self.current_speed = max(15.0, self.current_speed - 18.0)
                pattern = "SUDDEN_DECELERATION"
            elif target_anomaly == "SUDDEN_ACCELERATION":
                self.current_accel = random.uniform(3.9, 5.2)
                self.current_speed = min(130.0, self.current_speed + 16.0)
                pattern = "SUDDEN_ACCELERATION"
            elif target_anomaly == "ERRATIC_SPEED_FLUCTUATION":
                self.current_accel = random.uniform(-3.5, 3.5)
                self.current_speed += random.choice([-15.0, 15.0])
                pattern = "ERRATIC_SPEED_FLUCTUATION"
            elif target_anomaly == "HIGH_SPEED_DRIFT":
                self.current_speed = max(95.0, self.current_speed)
                self.current_steering = random.uniform(28.0, 45.0)
                self.current_accel = random.uniform(-2.0, 2.0)
                pattern = "HIGH_SPEED_DRIFT"
        else:
            # Natural highway cruise variation
            self.current_accel = round(random.uniform(-0.8, 0.9), 2)
            self.current_speed = round(max(30.0, min(125.0, self.current_speed + self.current_accel * 0.8)), 1)
            self.current_steering = round(random.uniform(-4.0, 4.0), 1)

            # Natural rule-based detection
            if self.current_accel <= -4.5:
                pattern = "SUDDEN_DECELERATION"
            elif self.current_accel >= 3.8:
                pattern = "SUDDEN_ACCELERATION"

        reading = {
            "time": datetime.utcnow().strftime("%H:%M:%S"),
            "vehicle_id": self.vehicle_id,
            "speed_kmh": round(self.current_speed, 1),
            "acceleration_ms2": round(self.current_accel, 2),
            "steering_angle": round(self.current_steering, 1),
            "pattern_detected": pattern
        }

        self.history.append(reading)
        if len(self.history) > 60:
            self.history.pop(0)

        return reading

    def get_recent_history(self, limit: int = 40) -> List[Dict[str, Any]]:
        return self.history[-limit:]

telemetry_engine = TelemetrySimulator("DG-001")
