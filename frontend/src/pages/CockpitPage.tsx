import React, { useEffect } from 'react'
import { Eye, ShieldAlert, Radio, Activity, Volume2 } from 'lucide-react'
import { VideoOverlayCanvas } from '../components/cockpit/VideoOverlayCanvas'
import { RiskGauge } from '../components/cockpit/RiskGauge'
import { TelemetryPills } from '../components/cockpit/TelemetryPills'
import { useDriveGuardStore } from '../store/useDriveGuardStore'
import { api } from '../services/api'

export const CockpitPage: React.FC = () => {
  const {
    riskScore,
    riskLevel,
    riskColor,
    blinkRate,
    sessionYawns,
    perclos,
    eyeClosureSeconds,
    gazeDistracted,
    gazeDuration,
    vehicleId,
    speedKmh,
    updateCockpitState,
    addTelemetryPoint,
    triggerSpokenAlert,
  } = useDriveGuardStore()

  // Real-time WebSocket or REST Polling Hook
  useEffect(() => {
    let ws: WebSocket | null = null
    let pollInterval: any = null

    const connectWebSocket = () => {
      const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      const wsUrl = `${proto}//${window.location.host}/ws/cockpit`

      try {
        ws = new WebSocket(wsUrl)
        ws.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data)
            if (data.type === 'TELEMETRY_FRAME') {
              if (data.telemetry) {
                addTelemetryPoint(data.telemetry)
              }
              if (data.risk_fusion) {
                updateCockpitState({
                  riskScore: data.risk_fusion.score,
                  riskLevel: data.risk_fusion.level,
                  riskColor: data.risk_fusion.color,
                  activeAlerts: data.risk_fusion.alerts || [],
                })
              }
            }
          } catch (e) {
            console.warn('WS parse error:', e)
          }
        }

        ws.onerror = () => {
          // Fallback to HTTP polling if WS not available
          startPolling()
        }
      } catch (err) {
        startPolling()
      }
    }

    const startPolling = () => {
      if (pollInterval) return
      pollInterval = setInterval(async () => {
        try {
          const state = await api.getCockpitState()
          if (state.telemetry) {
            addTelemetryPoint(state.telemetry)
          }
          if (state.risk_fusion) {
            updateCockpitState({
              riskScore: state.risk_fusion.score,
              riskLevel: state.risk_fusion.level,
              riskColor: state.risk_fusion.color,
              activeAlerts: state.risk_fusion.alerts || [],
            })
          }
        } catch (e) {
          // ignore
        }
      }, 1000)
    }

    connectWebSocket()

    return () => {
      if (ws) ws.close()
      if (pollInterval) clearInterval(pollInterval)
    }
  }, [addTelemetryPoint, updateCockpitState, triggerSpokenAlert])

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold font-mono text-slate-100 flex items-center gap-2.5">
            <Eye className="w-6 h-6 text-cyan-400" />
            DRIVER SAFETY COCKPIT & LIVE IN-CABIN HUD
          </h2>
          <p className="text-xs text-slate-400 font-mono">
            Sub-100ms multi-stream inference: EfficientNetB0 eye closure, YOLOv8 face fatigue & cabin distractions
          </p>
        </div>

        <div className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-900 border border-slate-800 font-mono text-xs text-cyan-400">
          <Radio className="w-3.5 h-3.5 animate-pulse text-emerald-400" />
          <span>INFERENCE: WEBRTC / CANVAS STREAM ACTIVE</span>
        </div>
      </div>

      {/* Main Cockpit Layout: Video on Left, Fused Gauge & Stats on Right */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Video Overlay Canvas */}
        <div className="lg:col-span-8 space-y-4">
          <VideoOverlayCanvas />
        </div>

        {/* Right: Risk Gauge & Driver Health Card */}
        <div className="lg:col-span-4 flex flex-col justify-between space-y-4">
          <RiskGauge score={riskScore} level={riskLevel} color={riskColor} />

          {/* Quick Real-Time Metrics Card */}
          <div className="p-4 rounded-2xl bg-slate-900/70 border border-slate-800 space-y-3 font-mono text-xs">
            <span className="font-bold text-slate-300 block mb-1">COGNITIVE BIOMETRICS</span>

            <div className="flex justify-between items-center py-1.5 border-b border-slate-800/80">
              <span className="text-slate-400">Blink Rate:</span>
              <span className="font-bold text-slate-200">{blinkRate.toFixed(0)} blinks/min</span>
            </div>

            <div className="flex justify-between items-center py-1.5 border-b border-slate-800/80">
              <span className="text-slate-400">Eye Closure (Continuous):</span>
              <span
                className={`font-bold ${
                  eyeClosureSeconds >= 1.5 ? 'text-rose-400 animate-pulse' : 'text-emerald-400'
                }`}
              >
                {eyeClosureSeconds.toFixed(1)}s
              </span>
            </div>

            <div className="flex justify-between items-center py-1.5 border-b border-slate-800/80">
              <span className="text-slate-400">Head Pose & Gaze:</span>
              <span className={`font-bold ${gazeDistracted ? 'text-amber-400' : 'text-emerald-400'}`}>
                {gazeDistracted ? `DISTRACTED (${gazeDuration.toFixed(1)}s)` : 'ROAD AHEAD'}
              </span>
            </div>

            <div className="flex justify-between items-center py-1.5 border-b border-slate-800/80">
              <span className="text-slate-400">PERCLOS (60s rolling):</span>
              <span className="font-bold text-cyan-400">
                {perclos <= 1.0 ? (perclos * 100).toFixed(1) : Math.min(100, perclos).toFixed(1)}%
              </span>
            </div>

            <div className="flex justify-between items-center py-1.5">
              <span className="text-slate-400">Session Yawns:</span>
              <span className="font-bold text-amber-400">{sessionYawns} events</span>
            </div>
          </div>
        </div>
      </div>

      {/* Bottom: Fatigue Injection & Distraction Gates */}
      <TelemetryPills />
    </div>
  )
}
