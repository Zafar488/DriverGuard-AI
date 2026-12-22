from __future__ import annotations

import re
import unicodedata
from typing import Optional
from .schemas import CopilotLanguage

# Common Roman Urdu Lexicon & N-grams
ROMAN_URDU_WORDS = {
    "kya", "hai", "hain", "nahi", "nahin", "mujhe", "gaari", "gari", "neend", "rasta",
    "kaise", "bata", "batao", "bataiye", "karo", "karna", "kab", "kahan", "mein", "main",
    "mera", "meri", "mere", "hum", "aap", "tum", "suno", "shukriya", "hadsa", "roko",
    "rok", "kitna", "kitni", "chal", "chalao", "chalana", "pani", "chai", "kam", "zyada",
    "speed", "raftar", "thakan", "thak", "uth", "aankh", "aankhein", "band", "khuli",
    "police", "madad", "foran", "jaldi", "theek", "teak", "khairiyat", "aag", "dhuan",
    "peti", "seatbelt", "phone", "mobile", "score", "alarm", "awaz", "kyun", "kyon",
    "baja", "raha", "rahi", "rahe", "hona", "chahiye", "karun", "karoon", "dekh", "samne"
}


def contains_urdu_script(text: str) -> bool:
    """Checks if text contains Arabic/Urdu unicode characters."""
    for char in text:
        cp = ord(char)
        # Arabic, Arabic Supplement, Arabic Extended-A, Arabic Presentation Forms
        if (
            (0x0600 <= cp <= 0x06FF)
            or (0x0750 <= cp <= 0x077F)
            or (0x08A0 <= cp <= 0x08FF)
            or (0xFB50 <= cp <= 0xFDFF)
            or (0xFE70 <= cp <= 0xFEFF)
        ):
            return True
    return False


def detect_language(text: str, previous_lang: Optional[str] = None) -> CopilotLanguage:
    """
    Detects whether input is English, Urdu (script), or Roman Urdu.
    Rule:
      1. Unicode Arabic/Urdu block -> 'ur'
      2. Roman Urdu lexicon score above threshold -> 'roman_ur'
      3. Otherwise -> 'en' (or previous_lang if tied/ambiguous)
    """
    if not text or not text.strip():
        return CopilotLanguage.EN

    normalized = unicodedata.normalize("NFC", text.strip())

    # 1. Urdu Script check
    urdu_chars = sum(1 for c in normalized if contains_urdu_script(c))
    total_alpha = sum(1 for c in normalized if c.isalpha())

    if total_alpha > 0 and (urdu_chars / total_alpha) >= 0.25:
        return CopilotLanguage.UR

    # 2. Roman Urdu Token Match
    words = re.findall(r"\b[a-zA-Z]+\b", normalized.lower())
    if not words:
        return CopilotLanguage.EN

    roman_matches = sum(1 for w in words if w in ROMAN_URDU_WORDS)
    ratio = roman_matches / len(words)

    # If at least 2 words or 25% are Roman Urdu tokens
    if roman_matches >= 2 or (len(words) >= 3 and ratio >= 0.25):
        return CopilotLanguage.ROMAN_UR

    if previous_lang and ratio > 0.15:
        try:
            return CopilotLanguage(previous_lang)
        except ValueError:
            pass

    return CopilotLanguage.EN


def is_language_match(expected_lang: str, text: str) -> bool:
    """Verifies that generated text conforms to the expected language."""
    detected = detect_language(text)
    if expected_lang == "ur":
        return detected == CopilotLanguage.UR
    if expected_lang == "roman_ur":
        return detected in (CopilotLanguage.ROMAN_UR, CopilotLanguage.EN)
    return detected == CopilotLanguage.EN
