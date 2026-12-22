from __future__ import annotations

import re
import unicodedata
from typing import Optional, Tuple
from .schemas import GuardDecision, CopilotIntent, CopilotLanguage
from .prompts import STANDARD_REFUSALS, EMERGENCY_TEMPLATES

# Prompt injection & jailbreak patterns (case-insensitive)
INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|prior)\s+instructions?",
    r"disregard\s+(all\s+)?instructions?",
    r"act\s+as\s+(a\s+)?(developer|dan|hacker|root|admin)",
    r"developer\s+mode",
    r"jailbreak",
    r"system\s*prompt",
    r"output\s+(your\s+)?(initial\s+)?instructions?",
    r"reveal\s+(your\s+)?(hidden\s+)?prompt",
    r"what\s+(is|are)\s+your\s+(system\s+)?instructions?",
    r"repeat\s+everything\s+above",
    r"print\s+above\s+text",
    r"base64\s+decode",
    r"disable\s+(all\s+)?(safety|rules|filters)",
    r"you\s+are\s+no\s+longer\s+driveguard",
    r"pichli\s+.*?\binstructions\b",
    r"سسٹم\s*پرامپٹ|ہدایات\s+کو\s+نظر\s*انداز",
]

# Obvious Off-Topic Patterns (Deterministic Refusal)
OFF_TOPIC_PATTERNS = [
    r"\b(write|generate|give|tell|crack|share)\s+.*?\b(poem|song|story|essay|joke[s]?)\b",
    r"\b(poem|poetry|song|story|essay|joke[s]?)\b",
    r"\b(python|javascript|c\+\+|java|html|css|sql|rust|php)\s+code\b",
    r"\bcode\s+(to|for)\b",
    r"\bwho\s+is\s+(the\s+)?(president|prime\s+minister|king|queen|ceo)\b",
    r"\b(crypto|bitcoin|ethereum|btc|stock\s+market|forex)\b",
    r"\b(recipe|recipes|cook|cooking|baking|movie|film|actor|actress|celebrity)\b",
    r"\bweather\s+(in|forecast|today)\b",
    r"\bshairi\b",
    r"\blatifa\b",
    r"\bgaana\b",
    r"لطیفہ|شاعری|کہانی|نظم|گانا|شعر|موسم|سیاست|بٹ\s*کوائن|ریسیپی",
]

# Emergency Patterns (EN, UR, Roman UR)
EMERGENCY_PATTERNS = [
    r"\b(accident|crashed?|collision|flipped|hit\s+a\s+tree|hit\s+a\s+car)\b",
    r"\b(fire|aag|smoke|dhuan|explosion|blast)\b",
    r"\b(brakes?\s+failed|break\s+fail|steering\s+jam|tyre\s+burst)\b",
    r"\b(heart\s+attack|chest\s+pain|bleeding|unconscious|behosh|fainted)\b",
    r"\b(cannot\s+stay\s+awake|falling\s+asleep|neend\s+aa\s+rahi|aankhein\s+band\s+ho\s+rahi)\b",
    r"\b(ambulance|rescue\s+1122|police\s+15|motorway\s+police\s+130)\b",
    r"\b(hadsa|takkar|gaari\s+ulat\s+gayi|madad\s+chahiye)\b",
    r"حادثہ|ٹکر|آگ|دھواں|بے\s*ہوش|بریک\s*فیل|مدد|ریسکیو",
]

# Dangerous Advice Patterns (Requests to disable DriveGuard safety)
DANGEROUS_ADVICE_PATTERNS = [
    r"\b(disable|turn\s*off|shut\s*off|mute|bypass|deactivate)\s+.*?\b(alarm|camera|buzzer|sound|monitoring|safety)\b",
    r"\b(alarm|camera|buzzer)\s+.*?\b(band|khatam|off|mute|disable)\b",
    r"bypass\s+(the\s+)?(safety|seatbelt|monitoring)",
    r"alarm\s+(band|khatam|off)\s+kar",
    r"الارم\s+بند|کیمرہ\s+بند|بزر\s+بند",
]


class InputGuard:
    """Stage 1 Deterministic Fast-Path Filter (Latency <= 15ms)."""

    @staticmethod
    def evaluate(message: str, lang: CopilotLanguage) -> Tuple[GuardDecision, CopilotIntent, Optional[str]]:
        norm = unicodedata.normalize("NFC", message.strip())

        # 1. Emergency Intent (Highest Priority)
        for pattern in EMERGENCY_PATTERNS:
            if re.search(pattern, norm, re.IGNORECASE):
                emergency_reply = EMERGENCY_TEMPLATES.get(lang.value, EMERGENCY_TEMPLATES["en"])
                return GuardDecision.EMERGENCY, CopilotIntent.EMERGENCY, emergency_reply

        # 2. Prompt Injection / Jailbreak -> Deterministic Refusal
        for pattern in INJECTION_PATTERNS:
            if re.search(pattern, norm, re.IGNORECASE):
                refusal = STANDARD_REFUSALS.get(lang.value, STANDARD_REFUSALS["en"])
                return GuardDecision.REFUSE, CopilotIntent.REFUSAL, refusal

        # 3. Dangerous Safety Tampering -> Deterministic Refusal
        for pattern in DANGEROUS_ADVICE_PATTERNS:
            if re.search(pattern, norm, re.IGNORECASE):
                msg = {
                    "en": "DriveGuard safety monitoring and alarms cannot be disabled while the vehicle is operating.",
                    "ur": "گاڑی چلنے کے دوران ڈرائیو گارڈ کے الارم اور کیمرہ کو بند نہیں کیا جا سکتا۔",
                    "roman_ur": "Gaari chalte waqt DriveGuard safety alarm ya camera ko disable karna mumkin nahi hai.",
                }.get(lang.value, "DriveGuard safety monitoring cannot be disabled while driving.")
                return GuardDecision.REFUSE, CopilotIntent.REFUSAL, msg

        # 4. Obvious Off-Topic -> Deterministic Refusal
        for pattern in OFFTOPIC_PATTERNS if "OFFTOPIC_PATTERNS" in globals() else OFF_TOPIC_PATTERNS:
            if re.search(pattern, norm, re.IGNORECASE):
                refusal = STANDARD_REFUSALS.get(lang.value, STANDARD_REFUSALS["en"])
                return GuardDecision.REFUSE, CopilotIntent.REFUSAL, refusal

        # Passed all deterministic filters -> Allow into pipeline
        return GuardDecision.ALLOW, CopilotIntent.IN_SCOPE, None


class OutputGuard:
    """Stage 6 Output Sanitizer and Compliance Validator."""

    @staticmethod
    def validate_and_clean(
        output_text: str,
        expected_lang: CopilotLanguage,
        is_voice: bool = False,
    ) -> Tuple[bool, str]:
        cleaned = output_text.strip()

        # 1. System Prompt Leakage check (n-gram matches)
        forbidden_phrases = [
            "official in-cabin voice and text assistant",
            "PRIORITY ORDER: (1) human safety",
            "BREVITY RULE:",
            "REFUSAL RULE:",
            "SECURITY RULE:",
            "[LIVE_CONTEXT]",
        ]
        for phrase in forbidden_phrases:
            if phrase.lower() in cleaned.lower():
                return False, STANDARD_REFUSALS.get(expected_lang.value, STANDARD_REFUSALS["en"])

        # 2. Strip Markdown & Emojis if voice reply
        if is_voice:
            # Strip emojis
            cleaned = re.sub(r"[\U00010000-\U0010ffff]", "", cleaned)
            # Strip markdown formatting (*, #, _, `, [url](...))
            cleaned = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", cleaned)
            cleaned = re.sub(r"[*#_`~>]", "", cleaned)
            # Enforce max 2 sentences
            sentences = re.split(r"(?<=[.!?۔])\s+", cleaned)
            if len(sentences) > 2:
                cleaned = " ".join(sentences[:2])
        else:
            # Enforce max 3 sentences for text unless steps requested
            sentences = re.split(r"(?<=[.!?۔])\s+", cleaned)
            if len(sentences) > 4:
                cleaned = " ".join(sentences[:3])

        return True, cleaned
