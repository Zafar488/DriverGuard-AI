import React, { useState } from 'react'
import {
  Smartphone,
  Shield,
  Cigarette,
  Zap,
  Eye,
  AlertOctagon,
  RefreshCw,
  BellRing,
  Volume2,
} from 'lucide-react'
import { useDriveGuardStore } from '../../store/useDriveGuardStore'
import { api } from '../../services/api'

export const TelemetryPills: React.FC = () => {
  const {
    perclos,
    eyeClosureSeconds,
    phoneDetected,
    seatbeltFastened,
    smokingDetected,
    recklessDetected,
    updateCockpitState,
    triggerSpokenAlert,
    testAudioCue,
    vehicleId,
    speedKmh,
  } = useDriveGuardStore()

  const [triggeringEmergency, setTriggeringEmergency] = useState(false)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  const handleSimulateCriticalDrowsiness = async () => {
    setTriggeringEmergency(true)
    setSuccessMsg(null)

    // 1. Update client state to continuous 3.2s closure
    updateCockpitState({
      eyeClosureSeconds: 3.2,
      perclos: 0.38,
      riskScore: 92.0,
      riskLevel: 'CRITICAL DANGER',
      riskColor: '#ef4444',
      activeAlerts: [
        {
          type: 'DROWSY',
          severity: 'CRITICAL',
          message: 'CRITICAL! Continuous eye closure >= 3.0s detected! Wake up!',
          audio_cue: 'alert_drowsy',
          spoken_urdu: 'Wake up! Drowsiness detected. Hoshiyar ho jayen!',
        },
      ],
    })

    // 2. Play crystal-clear pre-cached spoken alert
    await triggerSpokenAlert('alert_drowsy', 'Wake up! Drowsiness detected. Hoshiyar ho jayen!')

    try {
      // 3. Dispatch incident to FastAPI backend
      const res = await api.createIncident({
        vehicle_id: vehicleId,
        severity: 'CRITICAL',
        status: 'NEW',
        description: 'CONTINUOUS_EYE_CLOSURE',
        latitude: 33.6844,
        longitude: 73.0479,
        notes: 'Driver eyes closed continuously for 3.2s on Motorway M-2. Telegram Bot alerted.',
        speed_kmh: speedKmh,
      })

      setSuccessMsg(`Incident ${res.incident_id} created! Blackbox MP4 locked & Telegram Bot dispatched.`)
    } catch (e: any) {
      console.error(e)
    } finally {
      setTriggeringEmergency(false)
    }
  }

  const handleResetNormal = () => {
    updateCockpitState({
      eyeClosureSeconds: 0.0,
      perclos: 0.08,
      isYawning: false,
      yawnDuration: 0.0,
      phoneDetected: false,
      seatbeltFastened: true,
      smokingDetected: false,
      recklessDetected: false,
      riskScore: 12.0,
      riskLevel: 'NORMAL',
      riskColor: '#10b981',
      activeAlerts: [],
    })
    setSuccessMsg('Cockpit telemetry reset to baseline SAFE state.')
  }

  return (
    <div className="space-y-4">
      {/* Simulation Master Actions */}
      <div className="flex flex-wrap items-center justify-between gap-3 p-3.5 rounded-xl bg-slate-900/70 border border-slate-800">
        <div>
          <span className="text-xs font-mono font-bold text-slate-300">FATIGUE INJECTION & VOICE MODULE CONTROLS</span>
          <p className="text-[11px] text-slate-400">Trigger edge AI fatigue metrics or test audio alerts</p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handleSimulateCriticalDrowsiness}
            disabled={triggeringEmergency}
            className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-500 text-white font-mono text-xs font-bold transition-all shadow-lg shadow-rose-600/30"
          >
            <AlertOctagon className="w-4 h-4" />
            <span>{triggeringEmergency ? 'TRIGGERING...' : 'TRIGGER 3.2s DROWSY'}</span>
          </button>

          <button
            onClick={handleResetNormal}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 font-mono text-xs transition-all"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>RESET</span>
          </button>
        </div>
      </div>

      {successMsg && (
        <div className="p-2.5 rounded-lg bg-emerald-950/60 border border-emerald-800/80 text-emerald-300 font-mono text-xs flex items-center gap-2">
          <BellRing className="w-4 h-4 text-emerald-400" />
          <span>{successMsg}</span>
        </div>
      )}

      {/* Real-time Metric Sliders */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Continuous Eye Closure */}
        <div className="p-4 rounded-xl bg-slate-900/50 border border-slate-800 space-y-2">
          <div className="flex justify-between items-center text-xs font-mono">
            <span className="text-slate-400 flex items-center gap-1.5">
              <Eye className="w-4 h-4 text-cyan-400" />
              Continuous Eye Closure
            </span>
            <span
              className={`font-bold ${
                eyeClosureSeconds >= 3.0
                  ? 'text-rose-400'
                  : eyeClosureSeconds >= 1.5
                  ? 'text-amber-400'
                  : 'text-emerald-400'
              }`}
            >
              {eyeClosureSeconds.toFixed(1)}s
            </span>
          </div>
          <input
            type="range"
            min="0"
            max="4.5"
            step="0.1"
            value={eyeClosureSeconds}
            onChange={(e) => {
              const val = parseFloat(e.target.value)
              const score = val >= 3.0 ? 88 : val >= 1.5 ? 55 : 15
              updateCockpitState({
                eyeClosureSeconds: val,
                riskScore: score,
                riskLevel: val >= 3.0 ? 'CRITICAL DANGER' : val >= 1.5 ? 'WARNING' : 'NORMAL',
                riskColor: val >= 3.0 ? '#ef4444' : val >= 1.5 ? '#f97316' : '#10b981',
              })
              if (val >= 1.5) {
                triggerSpokenAlert('alert_drowsy', 'Wake up! Drowsiness detected. Hoshiyar ho jayen!')
              }
            }}
            className="w-full accent-cyan-400 h-1.5 bg-slate-800 rounded-lg cursor-pointer"
          />
          <div className="flex justify-between text-[10px] font-mono text-slate-400">
            <span>0.0s (Normal)</span>
            <span className="text-amber-400">1.5s (Warn)</span>
            <span className="text-rose-400">3.0s (Critical)</span>
          </div>
        </div>

        {/* PERCLOS Slider */}
        <div className="p-4 rounded-xl bg-slate-900/50 border border-slate-800 space-y-2">
          <div className="flex justify-between items-center text-xs font-mono">
            <span className="text-slate-400 flex items-center gap-1.5">
              <Zap className="w-4 h-4 text-amber-400" />
              Rolling PERCLOS (60s)
            </span>
            <span
              className={`font-bold ${
                perclos > 0.30
                  ? 'text-rose-400'
                  : perclos > 0.15
                  ? 'text-amber-400'
                  : 'text-emerald-400'
              }`}
            >
              {perclos <= 1.0 ? (perclos * 100).toFixed(1) : Math.min(100, perclos).toFixed(1)}%
            </span>
          </div>
          <input
            type="range"
            min="0"
            max="0.50"
            step="0.01"
            value={perclos}
            onChange={(e) => {
              const p = parseFloat(e.target.value)
              updateCockpitState({ perclos: p })
            }}
            className="w-full accent-amber-400 h-1.5 bg-slate-800 rounded-lg cursor-pointer"
          />
          <div className="flex justify-between text-[10px] font-mono text-slate-400">
            <span>0%</span>
            <span className="text-amber-400">&gt; 15% (Attn)</span>
            <span className="text-rose-400">&gt; 30% (Critical)</span>
          </div>
        </div>
      </div>

      {/* Cabin Distraction Toggle Gates */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {/* Phone Gate */}
        <button
          onClick={() => {
            const next = !phoneDetected
            updateCockpitState({ phoneDetected: next })
            if (next) {
              triggerSpokenAlert('alert_phone', 'Distracted driving. Put your mobile phone away!')
            }
          }}
          className={`flex items-center justify-between p-3 rounded-xl border text-xs font-mono font-medium transition-all ${
            phoneDetected
              ? 'bg-rose-950/70 border-rose-600 text-rose-300'
              : 'bg-slate-900/50 border-slate-800 text-slate-400 hover:text-slate-200'
          }`}
        >
          <div className="flex items-center gap-2">
            <Smartphone className={`w-4 h-4 ${phoneDetected ? 'text-rose-400' : 'text-slate-500'}`} />
            <span>PHONE</span>
          </div>
          <span
            onClick={(e) => {
              e.stopPropagation()
              testAudioCue('alert_phone')
            }}
            className="p-1 hover:text-cyan-400"
            title="Preview phone alert audio"
          >
            <Volume2 className="w-3.5 h-3.5" />
          </span>
        </button>

        {/* Seatbelt Gate */}
        <button
          onClick={() => {
            const next = !seatbeltFastened
            updateCockpitState({ seatbeltFastened: next })
            if (!next) {
              triggerSpokenAlert('alert_seatbelt', 'Please fasten your seatbelt. Seatbelt bandhein!')
            }
          }}
          className={`flex items-center justify-between p-3 rounded-xl border text-xs font-mono font-medium transition-all ${
            !seatbeltFastened
              ? 'bg-rose-950/70 border-rose-600 text-rose-300'
              : 'bg-emerald-950/40 border-emerald-800/80 text-emerald-300'
          }`}
        >
          <div className="flex items-center gap-2">
            <Shield className={`w-4 h-4 ${seatbeltFastened ? 'text-emerald-400' : 'text-rose-400'}`} />
            <span>{seatbeltFastened ? 'SEATBELT ON' : 'SEATBELT OFF'}</span>
          </div>
          <span
            onClick={(e) => {
              e.stopPropagation()
              testAudioCue('alert_seatbelt')
            }}
            className="p-1 hover:text-cyan-400"
            title="Preview seatbelt alert audio"
          >
            <Volume2 className="w-3.5 h-3.5" />
          </span>
        </button>

        {/* Smoking Gate */}
        <button
          onClick={() => {
            const next = !smokingDetected
            updateCockpitState({ smokingDetected: next })
            if (next) {
              triggerSpokenAlert('alert_gaze', 'Please focus on the road ahead. Samne dekhein!')
            }
          }}
          className={`flex items-center justify-between p-3 rounded-xl border text-xs font-mono font-medium transition-all ${
            smokingDetected
              ? 'bg-orange-950/70 border-orange-600 text-orange-300'
              : 'bg-slate-900/50 border-slate-800 text-slate-400 hover:text-slate-200'
          }`}
        >
          <div className="flex items-center gap-2">
            <Cigarette className={`w-4 h-4 ${smokingDetected ? 'text-orange-400' : 'text-slate-500'}`} />
            <span>SMOKING</span>
          </div>
          <span
            onClick={(e) => {
              e.stopPropagation()
              testAudioCue('alert_gaze')
            }}
            className="p-1 hover:text-cyan-400"
            title="Preview gaze alert audio"
          >
            <Volume2 className="w-3.5 h-3.5" />
          </span>
        </button>

        {/* Reckless Gate */}
        <button
          onClick={() => {
            const next = !recklessDetected
            updateCockpitState({ recklessDetected: next })
            if (next) {
              triggerSpokenAlert('alert_reckless', 'Warning! Reckless driving behavior detected!')
            }
          }}
          className={`flex items-center justify-between p-3 rounded-xl border text-xs font-mono font-medium transition-all ${
            recklessDetected
              ? 'bg-rose-950/70 border-rose-600 text-rose-300 animate-pulse'
              : 'bg-slate-900/50 border-slate-800 text-slate-400 hover:text-slate-200'
          }`}
        >
          <div className="flex items-center gap-2">
            <Zap className={`w-4 h-4 ${recklessDetected ? 'text-rose-400' : 'text-slate-500'}`} />
            <span>RECKLESS</span>
          </div>
          <span
            onClick={(e) => {
              e.stopPropagation()
              testAudioCue('alert_reckless')
            }}
            className="p-1 hover:text-cyan-400"
            title="Preview reckless alert audio"
          >
            <Volume2 className="w-3.5 h-3.5" />
          </span>
        </button>
      </div>
    </div>
  )
}
