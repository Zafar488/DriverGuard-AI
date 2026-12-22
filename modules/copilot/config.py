from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv
from pydantic import BaseModel, Field

# Load environment
ROOT = Path(__file__).resolve().parents[2]
for p in [ROOT / ".env", Path(".env")]:
    if p.exists():
        load_dotenv(p)
        break

AUDIO_DIR = ROOT / "assets" / "audio" / "copilot"
AUDIO_DIR.mkdir(parents=True, exist_ok=True)


class CopilotSettings(BaseModel):
    GROQ_API_KEY: str = Field(default_factory=lambda: os.getenv("GROQ_API_KEY", ""))
    COPILOT_MODEL_PRIMARY: str = Field(
        default_factory=lambda: os.getenv("COPILOT_MODEL_PRIMARY", "llama-3.3-70b-versatile")
    )
    COPILOT_MODEL_FAST: str = Field(
        default_factory=lambda: os.getenv("COPILOT_MODEL_FAST", "llama-3.1-8b-instant")
    )
    COPILOT_TEMPERATURE: float = 0.2
    COPILOT_TOP_P: float = 0.9
    COPILOT_MAX_TOKENS_VOICE: int = 120
    COPILOT_MAX_TOKENS_TEXT: int = 300
    COPILOT_MAX_TOKENS_DETAILED: int = 500

    COPILOT_EMERGENCY_ESCALATE: bool = Field(
        default_factory=lambda: os.getenv("COPILOT_EMERGENCY_ESCALATE", "true").lower() in ("true", "1", "yes")
    )
    COPILOT_LOG_TEXT: bool = Field(
        default_factory=lambda: os.getenv("COPILOT_LOG_TEXT", "true").lower() in ("true", "1", "yes")
    )

    AUDIO_CACHE_DIR: Path = AUDIO_DIR
    MAX_AUDIO_AGE_SECONDS: int = 600
    MAX_AUDIO_FILES: int = 50

    RATE_LIMIT_PER_MINUTE: int = 20
    MAX_MESSAGE_CHARS: int = 500

    CIRCUIT_BREAKER_FAILURES: int = 3
    CIRCUIT_BREAKER_RESET_SECONDS: int = 30

    PROMPT_VERSION: str = "2.0.0"

    def is_groq_configured(self) -> bool:
        k = self.GROQ_API_KEY.strip().strip('"').strip("'")
        return bool(k and not k.startswith("gsk_mock") and len(k) > 10)


settings = CopilotSettings()
