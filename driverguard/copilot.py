from __future__ import annotations

import json
import logging
import os
import random
import time
import urllib.error
import urllib.request
from typing import Any

LOG = logging.getLogger("driveguard.copilot")

# Built-in Alertness Challenges (Brain activation for drowsy drivers)
OFFLINE_CHALLENGES: list[dict[str, Any]] = [
    {
        "question": "Pakistan ka sab se bara motorway konsa hai?",
        "options": ["M-2 (Lahore-Islamabad)", "M-9 (Karachi-Hyderabad)", "M-5 (Multan-Sukkur)"],
        "answer": "M-2 (Lahore-Islamabad)",
        "spoken": "Wake up driver sahab! Quick question: Pakistan ka sab se bara motorway konsa hai?",
    },
    {
        "question": "Dunya ka sab se uncha pahaar konsa hai?",
        "options": ["Mount Everest", "K2", "Nanga Parbat"],
        "answer": "Mount Everest",
        "spoken": "Driver sahab hoshiyar rahein! Dunya ka sab se uncha pahaar konsa hai?",
    },
    {
        "question": "Quick Mental Math: 15 + 27 kitnay hotay hain?",
        "options": ["42", "40", "44"],
        "answer": "42",
        "spoken": "Dimagh active karein! 15 plus 27 kitnay hotay hain?",
    },
    {
        "question": "Motorway par safe car following distance kam az kam kitna hona chahiye?",
        "options": ["2-Second Rule", "Half-second", "10 meters"],
        "answer": "2-Second Rule",
        "spoken": "Safety check! Motorway par car following distance ka konsa rule hai?",
    },
    {
        "question": "Dunya mein kitnay continents (bare-azam) hain?",
        "options": ["7", "5", "8"],
        "answer": "7",
        "spoken": "Neend bhagayein! Dunya mein total kitnay continents hain?",
    },
    {
        "question": "Quick Mental Math: 8 × 9 kitna hota hai?",
        "options": ["72", "64", "81"],
        "answer": "72",
        "spoken": "Focus check! 8 multiplied by 9 kitna hota hai?",
    },
    {
        "question": "Suraj kis samt (direction) se nikalta hai?",
        "options": ["Mashriq (East)", "Maghrib (West)", "Shamal (North)"],
        "answer": "Mashriq (East)",
        "spoken": "Attention test! Suraj kis samt se nikalta hai?",
    },
    {
        "question": "Gari ke side mirror ka blind spot check karne ka sahi tareeqa kya hai?",
        "options": ["Shoulder check / Glance", "Sirf rearview dekhna", "Horn bajana"],
        "answer": "Shoulder check / Glance",
        "spoken": "Road safety check! Blind spot check karne ke liye kya zaroori hai?",
    },
]


class AICopilot:
    """Hybrid AI Voice Copilot powered by Google Gemini with an offline automotive rule-brain fallback."""

    def __init__(self, api_key: str | None = None, model: str = "gemini-2.5-flash") -> None:
        if api_key is not None:
            self.api_key = api_key.strip("\"' ")
        else:
            self.api_key = os.getenv("GEMINI_API_KEY", "").strip("\"' ")
        self.model = model
        self.conversation_history: list[dict[str, str]] = []

    @property
    def is_online_ready(self) -> bool:
        return bool(self.api_key and len(self.api_key) > 15)

    def ask(self, user_prompt: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
        """Process driver question or voice prompt and generate concise, safe assistance."""
        prompt_text = str(user_prompt).strip()
        if not prompt_text:
            return {
                "reply": "Main aapka DriveGuard Copilot hoon. Aap mujhse driving stats ya nearest rest stop pooch saktay hain.",
                "source": "copilot_default",
            }

        ctx = context or {}
        speed = ctx.get("vehicle_speed_kmh", 0.0)
        score = ctx.get("safety_score", 100.0)
        drowsy_cnt = ctx.get("trip_drowsy_count", 0)
        yawn_cnt = ctx.get("trip_yawn_count", 0)

        # 1. Offline rule-based quick answers for vehicle telemetry
        p_lower = prompt_text.lower()
        if any(w in p_lower for w in ("score", "safety", "rating", "kaisa chal raha")):
            return {
                "reply": f"Aapka current safety score {score:.0f} out of 100 hai. Session mein {drowsy_cnt} drowsiness alerts aur {yawn_cnt} yawns record huway hain.",
                "source": "telemetry_engine",
            }
        if any(w in p_lower for w in ("speed", "raftar")):
            return {
                "reply": f"Aapki current vehicle speed {speed:.0f} km/h hai. Safe driving speed limit ka khayal rakhein.",
                "source": "telemetry_engine",
            }
        if any(w in p_lower for w in ("rest", "stop", "dhaba", "coffee", "chai", "pump", "petrol")):
            return {
                "reply": "Qareebi rest stops aur dhabas SafeTrace panel par map ke sath load ho chuke hain. Safe break zaroor lein!",
                "source": "poi_engine",
                "trigger_poi": True,
            }

        # 2. Online Gemini generation if configured
        if self.is_online_ready:
            try:
                system_context = (
                    "You are 'DriveGuard CoPilot', an automotive in-cabin voice assistant. "
                    "Your role is to keep the driver alert, safe, and focused on the road. "
                    "Keep all responses very concise (1 to 2 sentences maximum). "
                    "Speak politely in Roman Urdu or English matching the user's language. "
                    f"Live Telemetry Context: Speed={speed:.0f} km/h, SafetyScore={score:.0f}/100, DrowsinessCount={drowsy_cnt}. "
                    "Never ask the driver to look at their phone while driving."
                )
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent?key={self.api_key}"
                body = {
                    "contents": [
                        {
                            "role": "user",
                            "parts": [{"text": f"{system_context}\n\nDriver says: {prompt_text}"}],
                        }
                    ],
                    "generationConfig": {"temperature": 0.4, "maxOutputTokens": 100},
                }
                req = urllib.request.Request(
                    url,
                    data=json.dumps(body).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                )
                with urllib.request.urlopen(req, timeout=6) as response:
                    data = json.loads(response.read().decode("utf-8"))
                    text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
                    return {"reply": text, "source": f"gemini_{self.model}"}
            except Exception as exc:
                LOG.warning("Gemini copilot query failed; using fallback engine: %s", exc)

        # 3. Intelligent offline fallback responses
        fallback_replies = [
            f"DriveGuard Copilot online hai. Aapka safety score {score:.0f} hai. Sadak par focus rakhein!",
            "Samne dekhein aur dono hath steering wheel par rakhein. Main safe journey ke liye yahan hoon.",
            "Agar aap thakawat mehsoos kar rahe hain to qareebi service area par 10 minute ka waqfa zaroor lein.",
        ]
        return {"reply": random.choice(fallback_replies), "source": "offline_copilot"}

    def generate_alertness_challenge(self, reason: str = "DROWSINESS") -> dict[str, Any]:
        """Return an interactive trivia challenge to awaken a drowsy driver."""
        challenge = random.choice(OFFLINE_CHALLENGES).copy()
        challenge["reason"] = reason
        challenge["timestamp"] = time.time()
        return challenge

    def check_answer(self, user_answer: str, correct_answer: str) -> bool:
        """Evaluate driver's response to an alertness quiz."""
        ans = str(user_answer).strip().lower()
        expected = str(correct_answer).strip().lower()
        if ans == expected:
            return True
        # Partial keyword matching
        keywords = expected.split()
        return any(k in ans for k in keywords if len(k) > 2)


# Singleton Copilot instance
COPILOT = AICopilot()
