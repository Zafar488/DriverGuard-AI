import React from 'react'
import {
  LayoutDashboard,
  Eye,
  Activity,
  MapPin,
  AlertTriangle,
  FileText,
  Bot,
  Coffee,
} from 'lucide-react'

export type TabType = 'overview' | 'cockpit' | 'crashsense' | 'safetrace' | 'emergency' | 'reports'

interface SidebarProps {
  currentTab: TabType
  onSelectTab: (tab: TabType) => void
  onOpenCopilot: () => void
  onOpenPOI: () => void
}

export const Sidebar: React.FC<SidebarProps> = ({
  currentTab,
  onSelectTab,
  onOpenCopilot,
  onOpenPOI,
}) => {
  const navItems: { id: TabType; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
    { id: 'overview', label: 'Fleet Overview', icon: LayoutDashboard },
    { id: 'cockpit', label: 'Driver Cockpit', icon: Eye },
    { id: 'crashsense', label: 'CrashSense Telemetry', icon: Activity },
    { id: 'safetrace', label: 'SafeTrace & Blackbox', icon: MapPin },
    { id: 'emergency', label: 'Emergency Console', icon: AlertTriangle },
    { id: 'reports', label: 'Journey PDF Reports', icon: FileText },
  ]

  return (
    <aside className="w-64 bg-[#080c1a] border-r border-slate-800 flex flex-col justify-between p-4 flex-shrink-0">
      <div className="space-y-6">
        <div>
          <span className="text-[10px] font-mono uppercase tracking-wider text-slate-400 font-bold px-3">
            Fleet Operations
          </span>
          <nav className="mt-2 space-y-1">
            {navItems.map((item) => {
              const Icon = item.icon
              const isActive = currentTab === item.id
              return (
                <button
                  key={item.id}
                  onClick={() => onSelectTab(item.id)}
                  className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all ${
                    isActive
                      ? 'bg-gradient-to-r from-cyan-500/20 to-blue-500/10 text-cyan-400 border border-cyan-500/30 shadow-sm shadow-cyan-500/10'
                      : 'text-slate-400 hover:text-slate-200 hover:bg-slate-900/60'
                  }`}
                >
                  <Icon className={`w-4 h-4 ${isActive ? 'text-cyan-400' : 'text-slate-400'}`} />
                  <span>{item.label}</span>
                </button>
              )
            })}
          </nav>
        </div>

        {/* Quick AI & POI Utilities */}
        <div className="pt-4 border-t border-slate-800/80 space-y-2">
          <span className="text-[10px] font-mono uppercase tracking-wider text-slate-400 font-bold px-3">
            In-Cabin AI Assistant
          </span>

          <button
            onClick={onOpenCopilot}
            className="w-full flex items-center justify-between px-3 py-2 rounded-xl text-xs font-medium bg-slate-900/70 hover:bg-slate-800/80 border border-slate-800 text-slate-300 transition-all group"
          >
            <div className="flex items-center gap-2.5">
              <div className="w-6 h-6 rounded-lg bg-indigo-500/20 text-indigo-400 flex items-center justify-center">
                <Bot className="w-3.5 h-3.5" />
              </div>
              <span className="group-hover:text-indigo-300 transition-colors">AI Voice Copilot</span>
            </div>
            <span className="w-2 h-2 rounded-full bg-indigo-400 animate-pulse" />
          </button>

          <button
            onClick={onOpenPOI}
            className="w-full flex items-center justify-between px-3 py-2 rounded-xl text-xs font-medium bg-slate-900/70 hover:bg-slate-800/80 border border-slate-800 text-slate-300 transition-all group"
          >
            <div className="flex items-center gap-2.5">
              <div className="w-6 h-6 rounded-lg bg-amber-500/20 text-amber-400 flex items-center justify-center">
                <Coffee className="w-3.5 h-3.5" />
              </div>
              <span className="group-hover:text-amber-300 transition-colors">Rest Stop Recommender</span>
            </div>
            <span className="text-[10px] font-mono text-amber-400/90 font-bold">M-2 GPS</span>
          </button>
        </div>
      </div>

      {/* Footer Info */}
      <div className="p-3 rounded-xl bg-slate-900/50 border border-slate-800/80 text-[11px] font-mono text-slate-400 space-y-1">
        <div className="flex justify-between">
          <span>Active Edge Unit</span>
          <span className="text-cyan-400 font-bold">DG-001</span>
        </div>
        <div className="flex justify-between">
          <span>Firmware</span>
          <span className="text-slate-300">v2.5.4-RT</span>
        </div>
        <div className="flex justify-between">
          <span>Latency</span>
          <span className="text-emerald-400">24ms (Edge)</span>
        </div>
      </div>
    </aside>
  )
}
