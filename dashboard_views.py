from __future__ import annotations

import html
import json
import time
import urllib.request
import urllib.error
from pathlib import Path
from typing import Any, Dict, List, Optional

import streamlit as st
import streamlit.components.v1 as components

from modules.copilot import COPILOT_ENGINE, SPEECH_ENGINE, detect_language
from modules.copilot.schemas import ChatRequest, CopilotLanguage


def backend_health() -> tuple[bool, float]:
    started = time.perf_counter()
    try:
        with urllib.request.urlopen("http://127.0.0.1:8000/api/health", timeout=1.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("status") == "ok", (time.perf_counter() - started) * 1000.0
    except Exception:
        return False, (time.perf_counter() - started) * 1000.0


@st.fragment
def render_copilot_panel(current_speed: float = 75.0, current_score: float = 88.0) -> None:
    """
    DriveGuard In-Cabin Voice & Text Copilot Streamlit Fragment.
    Reruns independently without triggering full-page video loop reloads.
    """
    st.subheader("🎙️ DriveGuard Voice & Text Copilot v2.0")

    # Initialize Session State
    if "copilot_history" not in st.session_state:
        st.session_state.copilot_history = [
            {"role": "assistant", "content": "DriveGuard Copilot active. Your road focus is being continuously safeguarded. Safe travels!"}
        ]
    if "copilot_voice_output" not in st.session_state:
        st.session_state.copilot_voice_output = True
    if "copilot_audio_src" not in st.session_state:
        st.session_state.copilot_audio_src = None
    if "copilot_session_id" not in st.session_state:
        st.session_state.copilot_session_id = "st_session_01"

    # Status & Toggles Row
    col_stat, col_lang, col_toggle, col_mute = st.columns([1.5, 1.5, 2, 1.2])
    with col_stat:
        healthy, lat = backend_health()
        dot_color = "#10b981" if healthy else "#f59e0b"
        status_text = "Online" if healthy else "Edge Offline"
        st.markdown(f"<span style='color:{dot_color}'>●</span> <b>{status_text}</b> ({lat:.0f}ms)", unsafe_allow_html=True)

    with col_lang:
        last_msg = st.session_state.copilot_history[-1]["content"] if st.session_state.copilot_history else ""
        detected = detect_language(last_msg).value
        badge = "English" if detected == "en" else ("اردو (Urdu)" if detected == "ur" else "Roman Urdu")
        st.markdown(f"Lang: <b>{badge}</b>", unsafe_allow_html=True)

    with col_toggle:
        st.session_state.copilot_voice_output = st.checkbox("Voice Output (TTS)", value=st.session_state.copilot_voice_output)

    with col_mute:
        if st.button("🔇 Mute", key="copilot_mute_btn", help="Interrupt current audio playback"):
            SPEECH_ENGINE.mute()
            st.session_state.copilot_audio_src = None

    # Driver Moving Lock check (if speed > 80 km/h, restrict to voice only for safety)
    driver_locked = current_speed > 80.0
    if driver_locked:
        st.warning("⚠️ High Speed (80+ km/h): Text typing locked for driver safety. Please use Voice Input.")

    # Quick Action Chips
    st.markdown("**Quick Actions:**")
    q_cols = st.columns(5)
    chips = [
        ("Alarm Reason", "Why did the alarm sound?"),
        ("Feeling Drowsy", "Mujhe neend aa rahi hai, kya karun?"),
        ("Safety Score", "Mera safety score kitna hai?"),
        ("Nearest Rest Stop", "Next rest stop kahan hai?"),
        ("SOS Emergency", "Gaari ka hadsa ho gaya hai, madad bhejo!"),
    ]
    prompt_to_send = None
    for idx, (label, prompt_text) in enumerate(chips):
        with q_cols[idx]:
            if st.button(label, key=f"chip_{idx}"):
                prompt_to_send = prompt_text

    # Audio Player
    if st.session_state.copilot_audio_src:
        st.audio(st.session_state.copilot_audio_src, format="audio/mp3", autoplay=True)

    # Chat History Display
    chat_container = st.container(height=280)
    with chat_container:
        for turn in st.session_state.copilot_history:
            with st.chat_message(turn["role"]):
                is_urdu = any("\u0600" <= c <= "\u06FF" for c in turn["content"])
                if is_urdu:
                    st.markdown(
                        f"<div style='direction: rtl; text-align: right; font-family: Noto Nastaliq Urdu, Jameel Noori Nastaleeq, sans-serif;'>{html.escape(turn['content'])}</div>",
                        unsafe_allow_html=True,
                    )
                else:
                    st.write(turn["content"])

    # User Input Handling
    audio_upload = None
    if hasattr(st, "audio_input"):
        with st.expander("🎙️ Speak via Microphone", expanded=False):
            audio_upload = st.audio_input("Record Voice Query", key="copilot_mic_input")

    typed_input = None
    if not driver_locked:
        typed_input = st.chat_input("Ask driver rules or safety tips...")

    user_query = prompt_to_send or typed_input

    # If audio voice uploaded
    if audio_upload is not None:
        raw_audio = audio_upload.read()
        if raw_audio:
            with st.spinner("Transcribing speech..."):
                t_res = SPEECH_ENGINE.transcribe_audio_bytes(raw_audio)
                if t_res.text:
                    user_query = t_res.text

    # Process Query
    if user_query:
        st.session_state.copilot_history.append({"role": "user", "content": user_query})

        req = ChatRequest(
            message=user_query,
            session_id=st.session_state.copilot_session_id,
            voice_reply=st.session_state.copilot_voice_output,
            context={"speed_kmh": current_speed, "safety_score": current_score},
        )
        resp = COPILOT_ENGINE.process_chat(req)

        st.session_state.copilot_history.append({"role": "assistant", "content": resp.reply})

        if st.session_state.copilot_voice_output:
            try:
                audio_res = SPEECH_ENGINE.synthesize_speech(resp.reply, resp.language.value)
                st.session_state.copilot_audio_src = audio_res.file_path
            except Exception:
                st.session_state.copilot_audio_src = None

        st.rerun()
