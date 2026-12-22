"""DriveGuard-AI — Driver Safety Intelligence & Copilot Assistant."""
from __future__ import annotations

import streamlit as st

st.set_page_config(
    page_title="DriveGuard-AI · Driver Safety & Copilot",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

from dashboard_views import render_copilot_panel

st.title("🛡️ DriveGuard-AI — Fleet Safety Intelligence")
st.caption("Edge Computer Vision, Real-Time Telemetry & Bilingual AI Voice Copilot (Groq)")

col_hud, col_copilot = st.columns([1.2, 1.0])

with col_hud:
    st.subheader("📹 In-Cabin Driver HUD Simulator")
    st.info("Live Video Pipeline: 30 FPS Edge Telemetry & Deep Learning (YOLOv8 + EfficientNetB0).")

    m_cols = st.columns(3)
    with m_cols[0]:
        st.metric("Driver State", "ALERT", delta="Optimal")
    with m_cols[1]:
        st.metric("Vehicle Speed", "78.4 km/h", delta="Normal")
    with m_cols[2]:
        st.metric("Safety Score", "88 / 100", delta="-12 pts")

    st.markdown("---")
    st.markdown("### 🚘 Active In-Cabin Sensors")
    st.markdown("- **Eye Closure**: 0.0s (PERCLOS: 6%)")
    st.markdown("- **Yawn Tracker**: Normal (0.0s)")
    st.markdown("- **Seatbelt**: Fastened")
    st.markdown("- **Phone Distraction**: None Detected")

with col_copilot:
    render_copilot_panel(current_speed=78.4, current_score=88.0)
