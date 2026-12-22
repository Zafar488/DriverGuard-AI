import React from 'react'

interface RiskGaugeProps {
  score: number // 0 to 100
  level: string
  color: string
}

export const RiskGauge: React.FC<RiskGaugeProps> = ({ score, level, color }) => {
  // SVG circular arc calculation
  const radius = 64
  const strokeWidth = 10
  const circumference = 2 * Math.PI * radius
  const strokeDashoffset = circumference - (score / 100) * circumference

  return (
    <div className="flex flex-col items-center justify-center p-4 rounded-2xl bg-slate-900/60 border border-slate-800 relative overflow-hidden">
      <div className="relative w-40 h-40 flex items-center justify-center">
        {/* Glow backdrop */}
        <div
          className="absolute inset-4 rounded-full blur-2xl opacity-20 pointer-events-none transition-all duration-500"
          style={{ backgroundColor: color }}
        />

        <svg className="w-full h-full transform -rotate-90" viewBox="0 0 160 160">
          {/* Background Track */}
          <circle
            cx="80"
            cy="80"
            r={radius}
            stroke="#1e293b"
            strokeWidth={strokeWidth}
            fill="transparent"
          />
          {/* Colored Gauge Fill */}
          <circle
            cx="80"
            cy="80"
            r={radius}
            stroke={color}
            strokeWidth={strokeWidth}
            strokeDasharray={circumference}
            strokeDashoffset={strokeDashoffset}
            strokeLinecap="round"
            fill="transparent"
            className="transition-all duration-500 ease-out"
          />
        </svg>

        {/* Center Numbers */}
        <div className="absolute flex flex-col items-center justify-center">
          <span className="text-3xl font-extrabold font-mono text-slate-100 tracking-tight">
            {score.toFixed(0)}
          </span>
          <span className="text-[10px] font-mono uppercase tracking-widest text-slate-400">
            FUSED RISK
          </span>
        </div>
      </div>

      {/* Category Level Badge */}
      <div
        className="mt-2 px-3 py-1 rounded-full text-xs font-bold tracking-wider uppercase font-mono border transition-all duration-300"
        style={{
          borderColor: `${color}66`,
          backgroundColor: `${color}18`,
          color: color,
        }}
      >
        {level}
      </div>

      {/* Threshold Guide */}
      <div className="w-full mt-4 grid grid-cols-4 gap-1 text-[9px] font-mono text-center text-slate-400">
        <div className="py-0.5 rounded bg-emerald-950/40 text-emerald-400 border border-emerald-900/50">
          0-29 SAFE
        </div>
        <div className="py-0.5 rounded bg-yellow-950/40 text-yellow-400 border border-yellow-900/50">
          30-59 ATTN
        </div>
        <div className="py-0.5 rounded bg-orange-950/40 text-orange-400 border border-orange-900/50">
          60-79 WARN
        </div>
        <div className="py-0.5 rounded bg-rose-950/40 text-rose-400 border border-rose-900/50">
          80-100 CRIT
        </div>
      </div>
    </div>
  )
}
