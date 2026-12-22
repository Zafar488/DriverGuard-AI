import React from 'react'
import {
  Truck,
  ShieldCheck,
  AlertTriangle,
  Activity,
  Eye,
  FileText,
  MapPin,
  Bot,
  ArrowRight,
  TrendingUp,
} from 'lucide-react'
import { TabType } from '../components/layout/Sidebar'
import { useDriveGuardStore } from '../store/useDriveGuardStore'

interface OverviewPageProps {
  onSelectTab: (tab: TabType) => void
  onOpenCopilot: () => void
  onOpenPOI: () => void
}

export const OverviewPage: React.FC<OverviewPageProps> = ({
  onSelectTab,
  onOpenCopilot,
  onOpenPOI,
}) => {
  const { vehicleId, speedKmh, riskScore, riskLevel, riskColor, activeAlerts } = useDriveGuardStore()
  const safetyScore = Math.max(0, 100 - riskScore)

  return (
    <div className="space-y-6">
      {/* Top Banner */}
      <div className="p-6 rounded-2xl bg-gradient-to-r from-slate-900 via-slate-900 to-cyan-950/40 border border-slate-800 relative overflow-hidden">
        <div className="relative z-10 flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1">
            <span className="text-[11px] font-mono font-bold text-cyan-400 uppercase tracking-wider">
              COMMERCIAL FLEET INTELLIGENCE PLATFORM
            </span>
            <h1 className="text-2xl font-black font-mono text-slate-100">
              EXECUTIVE FLEET OVERVIEW
            </h1>
            <p className="text-xs text-slate-400 font-mono">
              Live multi-stream edge AI monitoring, blackbox preservation, and proactive fatigue mitigation
            </p>
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={() => onSelectTab('cockpit')}
              className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-slate-950 font-mono text-xs font-bold transition-all shadow-lg shadow-cyan-600/20"
            >
              <Eye className="w-4 h-4" />
              <span>LAUNCH DRIVER COCKPIT</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* KPI Stats Grid */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800">
          <div className="flex items-center justify-between text-slate-400 mb-2">
            <span className="text-xs font-mono">MONITORED FLEET</span>
            <Truck className="w-4 h-4 text-cyan-400" />
          </div>
          <div className="text-2xl font-black font-mono text-slate-100">12 / 12</div>
          <span className="text-[10px] font-mono text-emerald-400">100% Edge Units Online</span>
        </div>

        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800">
          <div className="flex items-center justify-between text-slate-400 mb-2">
            <span className="text-xs font-mono">AVERAGE FLEET SCORE</span>
            <ShieldCheck className="w-4 h-4 text-emerald-400" />
          </div>
          <div className="text-2xl font-black font-mono text-emerald-400">{safetyScore.toFixed(0)} / 100</div>
          <span className="text-[10px] font-mono text-slate-400">Target Benchmark: &gt; 85</span>
        </div>

        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800">
          <div className="flex items-center justify-between text-slate-400 mb-2">
            <span className="text-xs font-mono">ACTIVE ALERTS</span>
            <AlertTriangle className="w-4 h-4 text-amber-400" />
          </div>
          <div className="text-2xl font-black font-mono text-amber-400">
            {activeAlerts.length > 0 ? activeAlerts.length : '0'}
          </div>
          <span className="text-[10px] font-mono text-slate-400">1 Pending Audit</span>
        </div>

        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800">
          <div className="flex items-center justify-between text-slate-400 mb-2">
            <span className="text-xs font-mono">SAFEGUARDED DISTANCE</span>
            <TrendingUp className="w-4 h-4 text-blue-400" />
          </div>
          <div className="text-2xl font-black font-mono text-slate-100">4,820 KM</div>
          <span className="text-[10px] font-mono text-cyan-400">0 Critical Collisions</span>
        </div>
      </div>

      {/* Active Vehicle Card */}
      <div className="p-5 rounded-2xl bg-slate-900/70 border border-slate-800 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-slate-800 border border-slate-700 flex items-center justify-center text-cyan-400">
              <Truck className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-bold font-mono text-slate-100">UNIT {vehicleId}</span>
                <span className="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-cyan-950 text-cyan-400 border border-cyan-800">
                  VOLVO FH ELECTRIC
                </span>
              </div>
              <p className="text-xs text-slate-400 font-mono">Driver: Tariq Mahmood | Route: Motorway M-2 Northbound</p>
            </div>
          </div>

          <div
            className="px-3 py-1.5 rounded-xl border text-xs font-mono font-bold flex items-center gap-2"
            style={{ borderColor: `${riskColor}66`, backgroundColor: `${riskColor}15`, color: riskColor }}
          >
            <Activity className="w-4 h-4 animate-pulse" />
            <span>RISK LEVEL: {riskLevel} ({riskScore.toFixed(0)}/100)</span>
          </div>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs font-mono">
          <div className="p-3 rounded-xl bg-slate-950/70 border border-slate-800">
            <span className="text-slate-400 text-[10px] block">CRUISING SPEED</span>
            <span className="text-cyan-400 font-bold text-base">{speedKmh.toFixed(1)} km/h</span>
          </div>
          <div className="p-3 rounded-xl bg-slate-950/70 border border-slate-800">
            <span className="text-slate-400 text-[10px] block">BLACKBOX BUFFER</span>
            <span className="text-emerald-400 font-bold text-base">15s LOCKED</span>
          </div>
          <div className="p-3 rounded-xl bg-slate-950/70 border border-slate-800">
            <span className="text-slate-400 text-[10px] block">CABIN AUDIO</span>
            <span className="text-slate-200 font-bold text-base">DUAL EN / URDU</span>
          </div>
          <div className="p-3 rounded-xl bg-slate-950/70 border border-slate-800">
            <span className="text-slate-400 text-[10px] block">EMERGENCY BOT</span>
            <span className="text-purple-400 font-bold text-base">TELEGRAM READY</span>
          </div>
        </div>
      </div>

      {/* Operational Module Quick Links */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div
          onClick={() => onSelectTab('crashsense')}
          className="p-5 rounded-2xl bg-slate-900/50 hover:bg-slate-900/80 border border-slate-800 hover:border-cyan-500/50 transition-all cursor-pointer space-y-2 group"
        >
          <div className="w-8 h-8 rounded-lg bg-cyan-500/20 text-cyan-400 flex items-center justify-center group-hover:scale-110 transition-transform">
            <Activity className="w-4 h-4" />
          </div>
          <h4 className="text-sm font-bold font-mono text-slate-100">CrashSense Telemetry</h4>
          <p className="text-xs text-slate-400 font-mono">
            60 FPS dual-axis vehicle acceleration and braking anomaly curves.
          </p>
        </div>

        <div
          onClick={() => onSelectTab('safetrace')}
          className="p-5 rounded-2xl bg-slate-900/50 hover:bg-slate-900/80 border border-slate-800 hover:border-cyan-500/50 transition-all cursor-pointer space-y-2 group"
        >
          <div className="w-8 h-8 rounded-lg bg-emerald-500/20 text-emerald-400 flex items-center justify-center group-hover:scale-110 transition-transform">
            <MapPin className="w-4 h-4" />
          </div>
          <h4 className="text-sm font-bold font-mono text-slate-100">SafeTrace & Blackbox</h4>
          <p className="text-xs text-slate-400 font-mono">
            Fleet GPS map, geofencing, and frame-accurate 15s MP4 dashcam replay.
          </p>
        </div>

        <div
          onClick={() => onSelectTab('reports')}
          className="p-5 rounded-2xl bg-slate-900/50 hover:bg-slate-900/80 border border-slate-800 hover:border-cyan-500/50 transition-all cursor-pointer space-y-2 group"
        >
          <div className="w-8 h-8 rounded-lg bg-indigo-500/20 text-indigo-400 flex items-center justify-center group-hover:scale-110 transition-transform">
            <FileText className="w-4 h-4" />
          </div>
          <h4 className="text-sm font-bold font-mono text-slate-100">Executive PDF Audit</h4>
          <p className="text-xs text-slate-400 font-mono">
            Mathematical fatigue scorecard generation and one-click PDF export.
          </p>
        </div>
      </div>
    </div>
  )
}
