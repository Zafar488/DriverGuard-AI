import React from 'react'
import { Shield, Radio, Activity, Bell } from 'lucide-react'
import { AudioVoiceAlerts } from './AudioVoiceAlerts'
import { useDriveGuardStore } from '../../store/useDriveGuardStore'

export const Navbar: React.FC = () => {
  const { vehicleId, riskLevel, riskColor, speedKmh } = useDriveGuardStore()

  return (
    <header className="h-16 border-b border-slate-800 bg-[#080c1a]/95 backdrop-blur px-6 flex items-center justify-between sticky top-0 z-40">
      {/* Brand Identity */}
      <div className="flex items-center gap-3">
        <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-cyan-500 to-blue-600 flex items-center justify-center shadow-lg shadow-cyan-500/20">
          <Shield className="w-6 h-6 text-white" />
        </div>
        <div>
          <div className="flex items-center gap-2">
            <span className="font-extrabold tracking-wider text-base text-slate-100">DRIVEGUARD-AI</span>
            <span className="px-1.5 py-0.5 rounded text-[10px] font-mono font-bold bg-cyan-950 text-cyan-400 border border-cyan-800">
              ENTERPRISE v1.0
            </span>
          </div>
          <p className="text-[11px] text-slate-400 font-mono">Edge Fleet Intelligence & Driver Cockpit</p>
        </div>
      </div>

      {/* Center Status Indicators */}
      <div className="hidden lg:flex items-center gap-6">
        <div className="flex items-center gap-2 px-3 py-1 rounded-lg bg-slate-900/80 border border-slate-800 font-mono text-xs">
          <span className="text-slate-400">UNIT:</span>
          <span className="font-bold text-cyan-400">{vehicleId}</span>
          <span className="text-slate-600">|</span>
          <span className="text-slate-400">SPEED:</span>
          <span className="font-bold text-slate-200">{speedKmh.toFixed(1)} km/h</span>
        </div>

        <div
          className="flex items-center gap-2 px-3 py-1 rounded-lg border font-mono text-xs"
          style={{
            borderColor: `${riskColor}55`,
            backgroundColor: `${riskColor}15`,
            color: riskColor,
          }}
        >
          <Activity className="w-3.5 h-3.5 animate-pulse" />
          <span className="font-bold">STATUS: {riskLevel}</span>
        </div>

        <div className="flex items-center gap-1.5 text-xs text-emerald-400 font-mono">
          <span className="w-2 h-2 rounded-full bg-emerald-500 animate-ping" />
          <span>EDGE AI LIVE</span>
        </div>
      </div>

      {/* Right Controls: Voice Toggle & Alerts */}
      <div className="flex items-center gap-4">
        <AudioVoiceAlerts />
      </div>
    </header>
  )
}
