import React, { useState, useEffect } from 'react'
import {
  FileText,
  Download,
  Award,
  AlertTriangle,
  CheckCircle,
  ShieldCheck,
  TrendingDown,
  UserCheck,
} from 'lucide-react'
import { api } from '../services/api'
import { useDriveGuardStore } from '../store/useDriveGuardStore'

export const ReportsPage: React.FC = () => {
  const { vehicleId } = useDriveGuardStore()

  // Scorecard inputs
  const [driverName, setDriverName] = useState<string>('Tariq Mahmood')
  const [drowsyCount, setDrowsyCount] = useState<number>(1)
  const [yawnCount, setYawnCount] = useState<number>(3)
  const [distractionCount, setDistractionCount] = useState<number>(1)
  const [seatbeltViolations, setSeatbeltViolations] = useState<number>(0)
  const [distanceKm, setDistanceKm] = useState<number>(184.2)
  const [avgSpeed, setAvgSpeed] = useState<number>(68.5)
  const [downloading, setDownloading] = useState<boolean>(false)

  // Calculate score directly using formula
  // Score = max(0, 100 - (15*drowsy) - (5*yawns) - (10*distraction) - (10*seatbelt))
  const penalty =
    15 * drowsyCount + 5 * yawnCount + 10 * distractionCount + 10 * seatbeltViolations
  const score = Math.max(0, 100 - penalty)

  let badge = {
    title: 'EXCELLENT / SAFE DRIVER',
    color: '#10b981',
    bgColor: 'bg-emerald-950/60',
    borderColor: 'border-emerald-700',
    textColor: 'text-emerald-300',
  }
  if (score < 75) {
    badge = {
      title: 'HIGH RISK / REQUIRES COUNSELING',
      color: '#ef4444',
      bgColor: 'bg-rose-950/60',
      borderColor: 'border-rose-700',
      textColor: 'text-rose-300',
    }
  } else if (score < 90) {
    badge = {
      title: 'MODERATE RISK',
      color: '#f59e0b',
      bgColor: 'bg-amber-950/60',
      borderColor: 'border-amber-700',
      textColor: 'text-amber-300',
    }
  }

  const handleDownloadPDF = async () => {
    setDownloading(true)
    try {
      const blob = await api.exportTripPDF({
        vehicle_id: vehicleId,
        driver_name: driverName,
        start_time: '2026-11-08 08:30:00',
        end_time: '2026-11-08 11:45:00',
        distance_km: distanceKm,
        avg_speed_kmh: avgSpeed,
        max_speed_kmh: 104.2,
        drowsy_count: drowsyCount,
        yawn_count: yawnCount,
        distraction_count: distractionCount,
        seatbelt_violations: seatbeltViolations,
      })

      // Trigger browser file download
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `DriveGuard_Executive_Report_${vehicleId}_${new Date().toISOString().slice(0, 10)}.pdf`
      document.body.appendChild(a)
      a.click()
      a.remove()
      window.URL.revokeObjectURL(url)
    } catch (e) {
      console.error('Error downloading PDF:', e)
    } finally {
      setDownloading(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold font-mono text-slate-100 flex items-center gap-2.5">
            <FileText className="w-6 h-6 text-cyan-400" />
            DRIVER FATIGUE SCORECARD & EXECUTIVE PDF AUDIT
          </h2>
          <p className="text-xs text-slate-400 font-mono">
            Commercial journey compliance grading based on edge CV telemetry events
          </p>
        </div>

        <button
          onClick={handleDownloadPDF}
          disabled={downloading}
          className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-gradient-to-r from-cyan-600 to-blue-600 hover:from-cyan-500 hover:to-blue-500 text-white font-mono text-xs font-bold transition-all shadow-lg shadow-cyan-600/30"
        >
          <Download className="w-4 h-4" />
          <span>{downloading ? 'GENERATING PDF...' : '📥 DOWNLOAD TRIP REPORT (PDF)'}</span>
        </button>
      </div>

      {/* Main Scorecard Overview */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Score Banner Card */}
        <div className="p-6 rounded-2xl bg-slate-900/70 border border-slate-800 flex flex-col justify-between relative overflow-hidden">
          <div
            className="absolute top-0 right-0 w-32 h-32 rounded-full blur-3xl opacity-20 pointer-events-none"
            style={{ backgroundColor: badge.color }}
          />

          <div>
            <span className="text-[11px] font-mono text-slate-400 uppercase tracking-wider">
              JOURNEY COMPLIANCE RATING
            </span>
            <div className="flex items-baseline gap-2 mt-2">
              <span className="text-5xl font-black font-mono tracking-tight" style={{ color: badge.color }}>
                {score.toFixed(0)}
              </span>
              <span className="text-sm font-mono text-slate-400">/ 100 PTS</span>
            </div>

            <div
              className={`mt-3 inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-mono font-bold border ${badge.bgColor} ${badge.borderColor} ${badge.textColor}`}
            >
              <Award className="w-3.5 h-3.5" />
              <span>{badge.title}</span>
            </div>
          </div>

          <div className="mt-6 pt-4 border-t border-slate-800/80 text-xs font-mono space-y-1 text-slate-400">
            <div className="flex justify-between">
              <span>Driver:</span>
              <span className="text-slate-200 font-bold">{driverName}</span>
            </div>
            <div className="flex justify-between">
              <span>Vehicle Unit:</span>
              <span className="text-cyan-400 font-bold">{vehicleId}</span>
            </div>
            <div className="flex justify-between">
              <span>Total Distance:</span>
              <span className="text-slate-200">{distanceKm} km</span>
            </div>
          </div>
        </div>

        {/* Algorithm Formula & Mathematical Explainer */}
        <div className="p-6 rounded-2xl bg-slate-900/70 border border-slate-800 space-y-3 lg:col-span-2">
          <span className="text-xs font-mono font-bold text-slate-300">
            FATIGUE SCORE ALGORITHM (WEIGHTED DEDUCTION MATRIX)
          </span>

          <div className="p-3.5 rounded-xl bg-slate-950 border border-slate-800 font-mono text-xs text-cyan-300">
            Score = max(0, 100 - (15 &times; N_drowsy) - (5 &times; N_yawns) - (10 &times; N_distraction) - (10 &times; N_seatbelt))
          </div>

          {/* Interactive Sliders / Inputs */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 pt-2">
            <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 space-y-1">
              <span className="text-[10px] font-mono text-slate-400">DROWSY (&gt;= 1.5s)</span>
              <div className="flex items-center justify-between">
                <input
                  type="number"
                  min="0"
                  max="10"
                  value={drowsyCount}
                  onChange={(e) => setDrowsyCount(parseInt(e.target.value) || 0)}
                  className="w-16 bg-slate-900 border border-slate-700 rounded px-2 py-1 font-mono text-xs text-slate-100"
                />
                <span className="text-[10px] font-mono text-rose-400 font-bold">-15 pts</span>
              </div>
            </div>

            <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 space-y-1">
              <span className="text-[10px] font-mono text-slate-400">YAWN EVENTS</span>
              <div className="flex items-center justify-between">
                <input
                  type="number"
                  min="0"
                  max="15"
                  value={yawnCount}
                  onChange={(e) => setYawnCount(parseInt(e.target.value) || 0)}
                  className="w-16 bg-slate-900 border border-slate-700 rounded px-2 py-1 font-mono text-xs text-slate-100"
                />
                <span className="text-[10px] font-mono text-amber-400 font-bold">-5 pts</span>
              </div>
            </div>

            <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 space-y-1">
              <span className="text-[10px] font-mono text-slate-400">PHONE / SMOKING</span>
              <div className="flex items-center justify-between">
                <input
                  type="number"
                  min="0"
                  max="10"
                  value={distractionCount}
                  onChange={(e) => setDistractionCount(parseInt(e.target.value) || 0)}
                  className="w-16 bg-slate-900 border border-slate-700 rounded px-2 py-1 font-mono text-xs text-slate-100"
                />
                <span className="text-[10px] font-mono text-orange-400 font-bold">-10 pts</span>
              </div>
            </div>

            <div className="p-3 rounded-xl bg-slate-950/60 border border-slate-800 space-y-1">
              <span className="text-[10px] font-mono text-slate-400">SEATBELT VIOLATIONS</span>
              <div className="flex items-center justify-between">
                <input
                  type="number"
                  min="0"
                  max="10"
                  value={seatbeltViolations}
                  onChange={(e) => setSeatbeltViolations(parseInt(e.target.value) || 0)}
                  className="w-16 bg-slate-900 border border-slate-700 rounded px-2 py-1 font-mono text-xs text-slate-100"
                />
                <span className="text-[10px] font-mono text-rose-400 font-bold">-10 pts</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Breakdown Table */}
      <div className="p-5 rounded-2xl bg-slate-900/70 border border-slate-800 space-y-4">
        <span className="text-xs font-mono font-bold text-slate-300">
          JOURNEY AUDIT PENALTY SUMMARY
        </span>

        <div className="overflow-x-auto">
          <table className="w-full text-left font-mono text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400">
                <th className="pb-2">VIOLATION CATEGORY</th>
                <th className="pb-2">OCCURRENCES</th>
                <th className="pb-2">WEIGHT PER EVENT</th>
                <th className="pb-2">TOTAL DEDUCTION</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60 text-slate-300">
              <tr>
                <td className="py-2.5">Continuous Eye Closure (Drowsiness &ge; 1.5s)</td>
                <td className="py-2.5">{drowsyCount}</td>
                <td className="py-2.5 text-slate-400">-15 pts</td>
                <td className="py-2.5 font-bold text-rose-400">-{drowsyCount * 15} pts</td>
              </tr>
              <tr>
                <td className="py-2.5">Yawn Prolonged Events</td>
                <td className="py-2.5">{yawnCount}</td>
                <td className="py-2.5 text-slate-400">-5 pts</td>
                <td className="py-2.5 font-bold text-amber-400">-{yawnCount * 5} pts</td>
              </tr>
              <tr>
                <td className="py-2.5">Distraction (Phone / Smoking)</td>
                <td className="py-2.5">{distractionCount}</td>
                <td className="py-2.5 text-slate-400">-10 pts</td>
                <td className="py-2.5 font-bold text-orange-400">-{distractionCount * 10} pts</td>
              </tr>
              <tr>
                <td className="py-2.5">Seatbelt Non-Compliance</td>
                <td className="py-2.5">{seatbeltViolations}</td>
                <td className="py-2.5 text-slate-400">-10 pts</td>
                <td className="py-2.5 font-bold text-rose-400">-{seatbeltViolations * 10} pts</td>
              </tr>
              <tr className="bg-slate-950/60 font-bold">
                <td className="py-3 text-slate-200">TOTAL SAFETY COMPLIANCE GRADE</td>
                <td colSpan={2} className="py-3 text-slate-400">
                  Total Penalties: -{penalty} pts
                </td>
                <td className="py-3 text-base" style={{ color: badge.color }}>
                  {score.toFixed(0)} / 100
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
