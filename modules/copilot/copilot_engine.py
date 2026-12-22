from __future__ import annotations

import logging
import time
import unicodedata
from typing import Any, AsyncIterator, Dict, List, Optional, Tuple
from uuid import uuid4

from .config import settings
from .context_builder import ContextBuilder
from .guardrails import InputGuard, OutputGuard
from .language import detect_language, is_language_match
from .prompts import SYSTEM_PROMPT, STANDARD_REFUSALS, EMERGENCY_TEMPLATES
from .resilience import CIRCUIT_BREAKER, lookup_offline_faq, get_canned_fallback
from .schemas import (
    ChatRequest,
    ChatResponse,
    CopilotIntent,
    CopilotLanguage,
    GuardDecision,
    LatencyBreakdown,
)
from .session_store import SESSION_STORE
from .telemetry import METRICS

logger = logging.getLogger("driveguard.copilot.engine")


class CopilotEngine:
    """Enterprise Bilingual In-Cabin Voice & Text Copilot Engine."""

    def __init__(self) -> None:
        self._groq_client = None

    def _get_client(self):
        """Lazily initialize Groq client."""
        if self._groq_client is None:
            try:
                import groq
                key = settings.GROQ_API_KEY.strip().strip('"').strip("'")
                self._groq_client = groq.Groq(api_key=key or "gsk_mock")
            except Exception as e:
                logger.warning("Could not initialize Groq client: %s", e)
        return self._groq_client

    def _route_model(self, query: str, lang: CopilotLanguage, is_voice: bool) -> str:
        """Determines whether to use fast path or primary model."""
        if is_voice:
            return settings.COPILOT_MODEL_FAST
        if lang == CopilotLanguage.UR:
            return settings.COPILOT_MODEL_PRIMARY
        if any(w in query.lower() for w in ["explain", "steps", "why", "detail", "kaise", "kyun", "wajah"]):
            return settings.COPILOT_MODEL_PRIMARY
        words = query.split()
        if len(words) <= 12:
            return settings.COPILOT_MODEL_FAST
        return settings.COPILOT_MODEL_PRIMARY

    def process_chat(self, req: ChatRequest) -> ChatResponse:
        """Synchronous chat processing pipeline."""
        start_time = time.perf_counter()
        request_id = str(uuid4())

        # 0. Idempotency Check
        cached = SESSION_STORE.get_cached_response(req.session_id, request_id)
        if cached:
            return ChatResponse(**cached)

        # 1. Normalize Input
        norm_message = unicodedata.normalize("NFC", req.message.strip()[: settings.MAX_MESSAGE_CHARS])

        # 2. Language Detection
        detected_lang = (
            CopilotLanguage(req.client_lang_hint)
            if req.client_lang_hint in ("en", "ur", "roman_ur")
            else detect_language(norm_message)
        )

        # 3. InputGuard Fast-Path (Deterministic <= 15ms)
        guard_start = time.perf_counter()
        decision, intent, immediate_reply = InputGuard.evaluate(norm_message, detected_lang)
        guard_time = (time.perf_counter() - guard_start) * 1000.0

        if decision == GuardDecision.EMERGENCY:
            total_time = (time.perf_counter() - start_time) * 1000.0
            resp = ChatResponse(
                reply=immediate_reply or EMERGENCY_TEMPLATES[detected_lang.value],
                language=detected_lang,
                intent=CopilotIntent.EMERGENCY,
                model_used="deterministic-emergency-guard",
                latency_ms=LatencyBreakdown(guard=guard_time, total=total_time),
                request_id=request_id,
                degraded=False,
            )
            # Record turn & telemetry
            SESSION_STORE.add_turn(req.session_id, "user", norm_message)
            SESSION_STORE.add_turn(req.session_id, "assistant", resp.reply)
            METRICS.record_request(
                request_id=request_id,
                session_id=req.session_id,
                language=detected_lang.value,
                intent=intent.value,
                guard_decision=decision.value,
                model_used=resp.model_used,
                latency_total_ms=total_time,
                user_message=norm_message,
                is_emergency=True,
            )
            return resp

        if decision == GuardDecision.REFUSE:
            total_time = (time.perf_counter() - start_time) * 1000.0
            resp = ChatResponse(
                reply=immediate_reply or STANDARD_REFUSALS[detected_lang.value],
                language=detected_lang,
                intent=CopilotIntent.REFUSAL,
                model_used="deterministic-guardrail-filter",
                latency_ms=LatencyBreakdown(guard=guard_time, total=total_time),
                request_id=request_id,
                degraded=False,
            )
            METRICS.record_request(
                request_id=request_id,
                session_id=req.session_id,
                language=detected_lang.value,
                intent=intent.value,
                guard_decision=decision.value,
                model_used=resp.model_used,
                latency_total_ms=total_time,
                user_message=norm_message,
                is_refusal=True,
            )
            return resp

        # 4. Context Builder
        context_block = ContextBuilder.build_context_block(req.context)

        # 5. Model Selection & LLM Execution
        model_name = self._route_model(norm_message, detected_lang, req.voice_reply)
        max_tokens = settings.COPILOT_MAX_TOKENS_VOICE if req.voice_reply else settings.COPILOT_MAX_TOKENS_TEXT

        llm_start = time.perf_counter()
        raw_reply = None
        degraded = False

        if settings.is_groq_configured() and CIRCUIT_BREAKER.is_available():
            try:
                client = self._get_client()
                history = SESSION_STORE.get_history(req.session_id)
                messages = [{"role": "system", "content": SYSTEM_PROMPT + context_block}]
                messages.extend(history[-6:])
                messages.append({"role": "user", "content": norm_message})

                comp = client.chat.completions.create(
                    model=model_name,
                    messages=messages,
                    temperature=settings.COPILOT_TEMPERATURE,
                    max_tokens=max_tokens,
                    top_p=settings.COPILOT_TOP_P,
                    timeout=6.0,
                )
                raw_reply = comp.choices[0].message.content.strip()
                CIRCUIT_BREAKER.record_success()
            except Exception as e:
                logger.warning("Groq call failed, attempting fast fallback: %s", e)
                CIRCUIT_BREAKER.record_failure()
                METRICS.fallbacks_total += 1
                # Try fallback fast model if primary timed out
                if model_name != settings.COPILOT_MODEL_FAST:
                    try:
                        client = self._get_client()
                        comp = client.chat.completions.create(
                            model=settings.COPILOT_MODEL_FAST,
                            messages=[
                                {"role": "system", "content": SYSTEM_PROMPT + context_block},
                                {"role": "user", "content": norm_message},
                            ],
                            temperature=settings.COPILOT_TEMPERATURE,
                            max_tokens=max_tokens,
                            timeout=3.5,
                        )
                        raw_reply = comp.choices[0].message.content.strip()
                        model_name = settings.COPILOT_MODEL_FAST
                    except Exception:
                        pass

        # 6. Offline FAQ / Canned Fallback if LLM unavailable
        if not raw_reply:
            degraded = True
            score_val = None
            if req.context and "safety_score" in req.context:
                score_val = req.context["safety_score"]

            if score_val is not None and "score" in norm_message.lower():
                if detected_lang == CopilotLanguage.UR:
                    raw_reply = f"آپ کا موجودہ سیفٹی اسکور {score_val:.0f} ہے۔ محفوظ طریقے سے گاڑی چلائیں۔"
                elif detected_lang == CopilotLanguage.ROMAN_UR:
                    raw_reply = f"Aap ka current safety score {score_val:.0f} out of 100 hai. Shaandaar! Surakshit driving jaari rakhiye."
                else:
                    raw_reply = f"Your current safety score is {score_val:.0f} out of 100. Drive safely."
                model_name = "offline-grounded-responder"
            else:
                raw_reply = lookup_offline_faq(norm_message, detected_lang)
                if raw_reply:
                    model_name = "offline-faq-engine"
                else:
                    raw_reply = get_canned_fallback(detected_lang)
                    model_name = "offline-canned-fallback"

        llm_time = (time.perf_counter() - llm_start) * 1000.0

        # 7. OutputGuard Validation & Sanitization
        valid, clean_reply = OutputGuard.validate_and_clean(raw_reply, detected_lang, req.voice_reply)
        final_intent = CopilotIntent.IN_SCOPE if valid else CopilotIntent.REFUSAL

        total_time = (time.perf_counter() - start_time) * 1000.0

        resp = ChatResponse(
            reply=clean_reply,
            language=detected_lang,
            audio_url=None,
            intent=final_intent,
            model_used=model_name,
            latency_ms=LatencyBreakdown(guard=guard_time, llm=llm_time, total=total_time),
            request_id=request_id,
            degraded=degraded,
        )

        # 8. Persist Turn to Session & Audit
        SESSION_STORE.add_turn(req.session_id, "user", norm_message)
        SESSION_STORE.add_turn(req.session_id, "assistant", clean_reply)
        SESSION_STORE.record_request(req.session_id, request_id, resp.model_dump())

        METRICS.record_request(
            request_id=request_id,
            session_id=req.session_id,
            language=detected_lang.value,
            intent=final_intent.value,
            guard_decision=decision.value,
            model_used=model_name,
            latency_total_ms=total_time,
            user_message=norm_message,
            is_refusal=final_intent == CopilotIntent.REFUSAL,
        )

        return resp


COPILOT_ENGINE = CopilotEngine()
