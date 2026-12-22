from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, File, Form, Header, HTTPException, Request, Response, UploadFile, status
from fastapi.responses import FileResponse, StreamingResponse

from .config import settings, AUDIO_DIR
from .copilot_engine import COPILOT_ENGINE
from .schemas import (
    ChatRequest,
    ChatResponse,
    CopilotErrorDetail,
    CopilotErrorResponse,
    VoiceQueryResponse,
)
from .session_store import SESSION_STORE
from .speech_engine import SPEECH_ENGINE
from .telemetry import METRICS

router = APIRouter(prefix="/copilot")


@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(payload: ChatRequest, request: Request):
    client_ip = request.client.host if request.client else "127.0.0.1"
    if not METRICS.check_rate_limit(f"ip_{client_ip}", settings.RATE_LIMIT_PER_MINUTE):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please wait before asking another question.",
        )

    # Process chat through safety guardrails and LLM engine
    resp = COPILOT_ENGINE.process_chat(payload)

    # If voice reply requested, synthesize audio
    if payload.voice_reply:
        try:
            audio_res = await SPEECH_ENGINE.synthesize_speech_async(resp.reply, resp.language.value)
            resp.audio_url = f"/api/copilot/audio/{audio_res.file_id}"
        except Exception:
            resp.audio_url = None

    return resp


@router.post("/chat/stream")
async def chat_stream_endpoint(payload: ChatRequest, request: Request):
    client_ip = request.client.host if request.client else "127.0.0.1"
    if not METRICS.check_rate_limit(f"ip_{client_ip}", settings.RATE_LIMIT_PER_MINUTE):
        raise HTTPException(status_code=429, detail="Rate limit exceeded")

    resp = COPILOT_ENGINE.process_chat(payload)

    async def token_generator():
        words = resp.reply.split(" ")
        for i, word in enumerate(words):
            token = word + (" " if i < len(words) - 1 else "")
            data = json.dumps({"token": token, "request_id": resp.request_id})
            yield f"data: {data}\n\n"
            await asyncio.sleep(0.03)
        yield "data: [DONE]\n\n"

    return StreamingResponse(token_generator(), media_type="text/event-stream")


@router.post("/voice-query", response_model=VoiceQueryResponse)
async def voice_query_endpoint(
    audio: UploadFile = File(...),
    session_id: str = Form(default="default_session"),
    voice_reply: bool = Form(default=True),
    client_lang_hint: str = Form(default=None),
):
    # Validate MIME type and content length
    content_type = audio.content_type or ""
    if not any(t in content_type for t in ["audio", "video", "octet-stream", "wav", "mp3", "webm"]):
        raise HTTPException(status_code=400, detail="Invalid audio MIME format")

    audio_bytes = await audio.read()
    if len(audio_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Audio file exceeds 10 MB limit")

    # 1. Transcribe audio via Groq Whisper / SpeechEngine
    transcript_res = SPEECH_ENGINE.transcribe_audio_bytes(
        audio_bytes=audio_bytes,
        filename=audio.filename or "input.wav",
        language=client_lang_hint,
    )

    if not transcript_res.text:
        return VoiceQueryResponse(
            transcript="",
            reply="I could not hear that clearly. Please repeat or ask via text.",
            language="en",
            audio_url=None,
            intent="smalltalk_safe",
            model_used="stt-fallback",
            latency_ms={"guard": 0, "llm": 0, "tts": 0, "total": 0},
            degraded=True,
        )

    # 2. Process query through Copilot Engine
    chat_req = ChatRequest(
        message=transcript_res.text,
        session_id=session_id,
        voice_reply=voice_reply,
        client_lang_hint=client_lang_hint or transcript_res.language,
    )
    chat_resp = COPILOT_ENGINE.process_chat(chat_req)

    # 3. Synthesize voice response
    audio_url = None
    if voice_reply:
        try:
            audio_res = await SPEECH_ENGINE.synthesize_speech_async(chat_resp.reply, chat_resp.language.value)
            audio_url = f"/api/copilot/audio/{audio_res.file_id}"
        except Exception:
            pass

    return VoiceQueryResponse(
        transcript=transcript_res.text,
        reply=chat_resp.reply,
        language=chat_resp.language,
        audio_url=audio_url,
        intent=chat_resp.intent,
        model_used=chat_resp.model_used,
        latency_ms=chat_resp.latency_ms,
        request_id=chat_resp.request_id,
        degraded=chat_resp.degraded,
    )


@router.get("/audio/{file_id}")
async def get_audio_file(file_id: str):
    # UUID validation to prevent path traversal
    try:
        UUID(file_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid audio file UUID identifier")

    audio_path = AUDIO_DIR / f"{file_id}.mp3"
    if not audio_path.exists():
        raise HTTPException(status_code=404, detail="Audio file not found or expired")

    return FileResponse(
        str(audio_path),
        media_type="audio/mpeg",
        headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
    )


@router.get("/health")
def copilot_health():
    is_groq = settings.is_groq_configured()
    stats = METRICS.get_stats()
    return {
        "status": "ok",
        "service": "driveguard-copilot-v2",
        "prompt_version": settings.PROMPT_VERSION,
        "groq_configured": is_groq,
        "primary_model": settings.COPILOT_MODEL_PRIMARY,
        "fast_model": settings.COPILOT_MODEL_FAST,
        "edge_tts_available": True,
        "whisper_available": is_groq,
        "stats": stats,
    }


@router.delete("/session/{session_id}")
def clear_session(session_id: str):
    cleared = SESSION_STORE.clear(session_id)
    return {"session_id": session_id, "cleared": cleared}


@router.get("/metrics")
def get_metrics():
    return METRICS.get_stats()


# ======================================================================
# Cognitive Alertness Challenge Endpoints (Quiz & Answer Verification)
# ======================================================================
import random
from typing import Dict, Any, Optional
from pydantic import BaseModel

class VerifyAnswerRequest(BaseModel):
    quiz_id: Optional[str] = None
    user_answer: str
    expected_answer: Optional[str] = None

QUIZZES = [
    {
        "id": "quiz_1",
        "question": "Cognitive Quick-Check: What is 17 plus 28?",
        "options": ["45", "43", "47", "55"],
        "correct_answer": "45",
        "explanation": "17 + 28 = 45! Great mental sharpness, keep your eyes on the road!"
    },
    {
        "id": "quiz_2",
        "question": "Motorway Rule: What is the minimum recommended safe following distance at 100 km/h in seconds?",
        "options": ["1 second", "2 to 3 seconds", "5 seconds", "0.5 seconds"],
        "correct_answer": "2 to 3 seconds",
        "explanation": "Correct! Maintaining 2-3 seconds gives adequate stopping distance."
    },
    {
        "id": "quiz_3",
        "question": "Mental Awakening: Spell the word 'DRIVE' backwards.",
        "options": ["EVIRD", "EVIRE", "DRIVE", "EDIVR"],
        "correct_answer": "EVIRD",
        "explanation": "Spot on! EVIRD. Your cognitive reflexes are responsive."
    },
    {
        "id": "quiz_4",
        "question": "Cognitive Math: If your speed is 90 km/h, approximately how many meters do you travel in 1 second?",
        "options": ["15 meters", "25 meters", "50 meters", "90 meters"],
        "correct_answer": "25 meters",
        "explanation": "Correct! (90 * 1000) / 3600 = 25 meters per second."
    }
]

@router.get("/quiz")
def get_awakening_quiz(reason: Optional[str] = None):
    quiz = random.choice(QUIZZES)
    return {
        "quiz_id": quiz["id"],
        "question": quiz["question"],
        "options": quiz["options"],
        "spoken_prompt": f"Alertness Check: {quiz['question']}"
    }

@router.post("/verify-answer")
def verify_quiz_answer(payload: VerifyAnswerRequest):
    if payload.quiz_id:
        quiz = next((q for q in QUIZZES if q["id"] == payload.quiz_id), None)
    else:
        quiz = None

    if quiz:
        expected = quiz["correct_answer"]
        explanation = quiz["explanation"]
    elif payload.expected_answer:
        expected = payload.expected_answer
        explanation = f"Correct answer is {expected}."
    else:
        return {"status": "ERROR", "message": "Quiz ID or expected answer required"}

    is_correct = payload.user_answer.strip().lower() == expected.strip().lower()
    return {
        "is_correct": is_correct,
        "correct": is_correct,
        "correct_answer": expected,
        "feedback": explanation if is_correct else f"Incorrect. The answer was {expected}. Please consider pulling over for a 15-minute rest.",
        "spoken_response": "Well done! Focus restored." if is_correct else "Incorrect. Please stay alert or take a rest stop."
    }
