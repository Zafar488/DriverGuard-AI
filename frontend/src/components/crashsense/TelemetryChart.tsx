import React, { useState } from 'react'
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  CartesianGrid,
  ReferenceLine,
} from 'recharts'
import { Activity, AlertTriangle, ArrowDownCircle, ArrowUpCircle, Compass, Zap } from 'lucide-react'
import { useDriveGuardStore } from '../../store/useDriveGuardStore'
import { api } from '../../services/api'

export const TelemetryChart: React.FC = () => {
  const { telemetryHistory, speedKmh, accelerationMs2, addTelemetryPoint } = useDriveGuardStore()
  const [injecting, setInjecting] = useState<string | null>(null)

  const handleInjectAnomaly = async (type: string) => {
    setInjecting(type)
    try {
      await api.injectAnomaly(type)
    } catch (e) {
      console.error(e)
    } finally {
      setTimeout(() => setInjecting(null), 1000)
    }
  }

  // Format data for chart
  const data = telemetryHistory.length > 0 ? telemetryHistory : [
    { time: '11:20:00', speed_kmh: 75, acceleration_ms2: 0.1, pattern_detected: 'NORMAL' },
    { time: '11:20:05', speed_kmh: 78, acceleration_ms2: 0.4, pattern_detected: 'NORMAL' },
    { time: '11:20:10', speed_kmh: 72, acceleration_ms2: -1.2, pattern_detected: 'NORMAL' },
    { time: '11:20:15', speed_kmh: 58, acceleration_ms2: -4.8, pattern_detected: 'SUDDEN_DECELERATION' },
    { time: '11:20:20', speed_kmh: 65, acceleration_ms2: 1.5, pattern_detected: 'NORMAL' },
    { time: '11:20:25', speed_kmh: 82, acceleration_ms2: 3.9, pattern_detected: 'SUDDEN_ACCELERATION' },
  ]

  const recentAnomalies = data.filter((d) => d.pattern_detected !== 'NORMAL').slice(-6)

  return (
    <div className="space-y-6">
      {/* Top Metrics Banner */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 flex items-center justify-between">
          <div>
            <span className="text-[10px] font-mono text-slate-400">VEHICLE VELOCITY</span>
            <div className="text-2xl font-extrabold font-mono text-cyan-400">
              {speedKmh.toFixed(1)} <span className="text-xs text-slate-400">KM/H</span>
            </div>
          </div>
          <Activity className="w-6 h-6 text-cyan-500/50" />
        </div>

        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 flex items-center justify-between">
          <div>
            <span className="text-[10px] font-mono text-slate-400">LONGITUDINAL ACCEL</span>
            <div
              className={`text-2xl font-extrabold font-mono ${
                accelerationMs2 <= -4.5
                  ? 'text-rose-400'
                  : accelerationMs2 >= 3.8
                  ? 'text-amber-400'
                  : 'text-slate-200'
              }`}
            >
              {accelerationMs2 > 0 ? `+${accelerationMs2.toFixed(2)}` : accelerationMs2.toFixed(2)}{' '}
              <span className="text-xs text-slate-400">M/S²</span>
            </div>
          </div>
          {accelerationMs2 <= -4.5 ? (
            <ArrowDownCircle className="w-6 h-6 text-rose-500" />
          ) : (
            <ArrowUpCircle className="w-6 h-6 text-emerald-500/50" />
          )}
        </div>

        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 flex items-center justify-between">
          <div>
            <span className="text-[10px] font-mono text-slate-400">BRAKE THRESHOLD</span>
            <div className="text-2xl font-extrabold font-mono text-slate-300">
              -4.50 <span className="text-xs text-slate-400">M/S²</span>
            </div>
          </div>
          <AlertTriangle className="w-6 h-6 text-rose-500/50" />
        </div>

        <div className="p-4 rounded-xl bg-slate-900/60 border border-slate-800 flex items-center justify-between">
          <div>
            <span className="text-[10px] font-mono text-slate-400">SAMPLING RATE</span>
            <div className="text-2xl font-extrabold font-mono text-emerald-400">
              60 <span className="text-xs text-slate-400">FPS / CAN-BUS</span>
            </div>
          </div>
          <Zap className="w-6 h-6 text-emerald-500/50" />
        </div>
      </div>

      {/* Main Dual-Axis Chart Card */}
      <div className="p-5 rounded-2xl bg-slate-900/60 border border-slate-800 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold font-mono text-slate-100 flex items-center gap-2">
              <Activity className="w-4 h-4 text-cyan-400" />
              CRASHSENSE REAL-TIME DUAL-AXIS TELEMETRY STREAM
            </h3>
            <p className="text-xs text-slate-400 font-mono">
              Speed (km/h) vs Longitudinal Acceleration (m/s²) with anomaly detection gates
            </p>
          </div>

          {/* Anomaly Ingestion Triggers */}
          <div className="flex items-center gap-2">
            <button
              onClick={() => handleInjectAnomaly('SUDDEN_DECELERATION')}
              disabled={!!injecting}
              className="px-2.5 py-1.5 rounded-lg bg-rose-950/80 hover:bg-rose-900 border border-rose-700/80 text-rose-300 font-mono text-xs font-semibold flex items-center gap-1.5 transition-all"
            >
              <ArrowDownCircle className="w-3.5 h-3.5" />
              <span>HARD BRAKE</span>
            </button>

            <button
              onClick={() => handleInjectAnomaly('SUDDEN_ACCELERATION')}
              disabled={!!injecting}
              className="px-2.5 py-1.5 rounded-lg bg-amber-950/80 hover:bg-amber-900 border border-amber-700/80 text-amber-300 font-mono text-xs font-semibold flex items-center gap-1.5 transition-all"
            >
              <ArrowUpCircle className="w-3.5 h-3.5" />
              <span>HARD ACCEL</span>
            </button>

            <button
              onClick={() => handleInjectAnomaly('ERRATIC_SPEED_FLUCTUATION')}
              disabled={!!injecting}
              className="px-2.5 py-1.5 rounded-lg bg-purple-950/80 hover:bg-purple-900 border border-purple-700/80 text-purple-300 font-mono text-xs font-semibold flex items-center gap-1.5 transition-all"
            >
              <Zap className="w-3.5 h-3.5" />
              <span>ERRATIC</span>
            </button>

            <button
              onClick={() => handleInjectAnomaly('HIGH_SPEED_DRIFT')}
              disabled={!!injecting}
              className="px-2.5 py-1.5 rounded-lg bg-blue-950/80 hover:bg-blue-900 border border-blue-700/80 text-blue-300 font-mono text-xs font-semibold flex items-center gap-1.5 transition-all"
            >
              <Compass className="w-3.5 h-3.5" />
              <span>DRIFT</span>
            </button>
          </div>
        </div>

        {/* Recharts Dual-Axis Line Graph */}
        <div className="h-80 w-full pt-2">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data} margin={{ top: 10, right: 30, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="time" stroke="#64748b" tick={{ fontSize: 10, fill: '#64748b' }} />
              <YAxis
                yAxisId="speed"
                orientation="left"
                stroke="#06b6d4"
                domain={[0, 140]}
                tick={{ fontSize: 10, fill: '#06b6d4' }}
                label={{ value: 'Speed (km/h)', angle: -90, position: 'insideLeft', fill: '#06b6d4', fontSize: 10 }}
              />
              <YAxis
                yAxisId="accel"
                orientation="right"
                stroke="#f43f5e"
                domain={[-6, 6]}
                tick={{ fontSize: 10, fill: '#f43f5e' }}
                label={{ value: 'Accel (m/s²)', angle: 90, position: 'insideRight', fill: '#f43f5e', fontSize: 10 }}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#0a0f1f',
                  border: '1px solid #1e293b',
                  borderRadius: '0.75rem',
                  fontFamily: 'monospace',
                  fontSize: '11px',
                }}
              />
              <Legend wrapperStyle={{ fontSize: '11px', fontFamily: 'monospace' }} />

              {/* Threshold Lines */}
              <ReferenceLine yAxisId="accel" y={-4.5} stroke="#ef4444" strokeDasharray="4 4" label={{ value: 'Braking Threshold (-4.5)', fill: '#ef4444', fontSize: 10 }} />
              <ReferenceLine yAxisId="accel" y={3.8} stroke="#f59e0b" strokeDasharray="4 4" label={{ value: 'Hard Accel Threshold (+3.8)', fill: '#f59e0b', fontSize: 10 }} />

              <Line
                yAxisId="speed"
                type="monotone"
                dataKey="speed_kmh"
                name="Speed (km/h)"
                stroke="#06b6d4"
                strokeWidth={2.5}
                dot={false}
                isAnimationActive={false}
              />
              <Line
                yAxisId="accel"
                type="monotone"
                dataKey="acceleration_ms2"
                name="Acceleration (m/s²)"
                stroke="#f43f5e"
                strokeWidth={2}
                dot={false}
                isAnimationActive={false}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Anomaly Event Badge Timeline */}
      <div className="p-4 rounded-xl bg-slate-900/40 border border-slate-800 space-y-3">
        <span className="text-xs font-mono font-bold text-slate-300">RECENT TELEMETRY ANOMALY TIMELINE</span>
        {recentAnomalies.length === 0 ? (
          <p className="text-xs text-slate-500 font-mono">No telemetry anomalies detected in current rolling window.</p>
        ) : (
          <div className="flex flex-wrap gap-2">
            {recentAnomalies.map((item, idx) => (
              <div
                key={idx}
                className="px-3 py-1.5 rounded-lg bg-slate-950 border border-slate-700/80 text-xs font-mono flex items-center gap-2"
              >
                <span className="text-slate-400">{item.time}</span>
                <span className="text-rose-400 font-bold">{item.pattern_detected}</span>
                <span className="text-slate-500 text-[10px]">
                  ({item.speed_kmh} km/h, {item.acceleration_ms2} m/s²)
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
