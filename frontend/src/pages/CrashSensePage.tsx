import React from 'react'
import { Activity } from 'lucide-react'
import { TelemetryChart } from '../components/crashsense/TelemetryChart'

export const CrashSensePage: React.FC = () => {
  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h2 className="text-xl font-bold font-mono text-slate-100 flex items-center gap-2.5">
          <Activity className="w-6 h-6 text-cyan-400" />
          CRASHSENSE VEHICLE TELEMETRY SIMULATOR & ANOMALY VIEWER
        </h2>
        <p className="text-xs text-slate-400 font-mono">
          High-frequency CAN-bus simulation detecting sudden deceleration, acceleration spikes, and high-speed drift
        </p>
      </div>

      <TelemetryChart />
    </div>
  )
}
