import React, { useState, useEffect } from 'react'
import { Coffee, MapPin, Navigation, Clock, AlertTriangle, X, ExternalLink, ShieldCheck } from 'lucide-react'
import { api } from '../../services/api'
import { useDriveGuardStore } from '../../store/useDriveGuardStore'

interface RestStopModalProps {
  isOpen: boolean
  onClose: () => void
}

export const RestStopModal: React.FC<RestStopModalProps> = ({ isOpen, onClose }) => {
  const { currentLat, currentLng, speedKmh, riskScore } = useDriveGuardStore()
  const [restStops, setRestStops] = useState<any[]>([])
  const [breakStatus, setBreakStatus] = useState<any | null>(null)
  const [loading, setLoading] = useState(false)

  const safetyScore = 100 - riskScore

  useEffect(() => {
    if (isOpen) {
      setLoading(true)
      Promise.all([
        api.getNearbyRestStops(currentLat, currentLng, speedKmh),
        api.getBreakStatus(safetyScore, 75), // 75 mins driving demo
      ])
        .then(([poiData, statusData]) => {
          setRestStops(poiData.recommendations || [])
          setBreakStatus(statusData)
        })
        .catch(console.error)
        .finally(() => setLoading(false))
    }
  }, [isOpen, currentLat, currentLng, speedKmh, safetyScore])

  if (!isOpen) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-in fade-in duration-200">
      <div className="w-full max-w-2xl bg-[#080c1a] border border-slate-800 rounded-2xl shadow-2xl overflow-hidden flex flex-col max-h-[85vh]">
        {/* Header */}
        <div className="p-4 border-b border-slate-800 flex items-center justify-between bg-slate-900/60">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-amber-500/20 text-amber-400 flex items-center justify-center">
              <Coffee className="w-4 h-4" />
            </div>
            <div>
              <h3 className="text-sm font-bold font-mono text-slate-100">
                SMART REST-STOP & COFFEE RECOMMENDER (M-2 GPS POI)
              </h3>
              <p className="text-[10px] font-mono text-slate-400">
                Geodesic Haversine calculation for nearest service plazas & rest pods
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-slate-800 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Break Advisor Card */}
        {breakStatus && (
          <div
            className={`p-4 border-b font-mono text-xs ${
              breakStatus.needs_break
                ? 'bg-rose-950/40 border-rose-900/60 text-rose-300'
                : 'bg-emerald-950/40 border-emerald-900/60 text-emerald-300'
            }`}
          >
            <div className="flex items-center gap-2 font-bold mb-1">
              {breakStatus.needs_break ? (
                <AlertTriangle className="w-4 h-4 text-rose-400" />
              ) : (
                <ShieldCheck className="w-4 h-4 text-emerald-400" />
              )}
              <span>DRIVER BREAK ADVISOR: {breakStatus.recommendation}</span>
            </div>
            <ul className="list-disc list-inside text-[11px] text-slate-300 space-y-0.5">
              {breakStatus.reasons.map((r: string, idx: number) => (
                <li key={idx}>{r}</li>
              ))}
            </ul>
          </div>
        )}

        {/* Rest Stops List */}
        <div className="p-4 flex-1 overflow-y-auto space-y-3">
          {loading ? (
            <div className="py-12 text-center text-xs font-mono text-slate-400">
              Querying highway satellite POI coordinates...
            </div>
          ) : restStops.length === 0 ? (
            <div className="py-12 text-center text-xs font-mono text-slate-500">
              No service plazas detected within 100km.
            </div>
          ) : (
            restStops.map((stop) => (
              <div
                key={stop.id}
                className="p-3.5 rounded-xl bg-slate-900/60 border border-slate-800 hover:border-amber-500/50 transition-all flex flex-col md:flex-row md:items-center justify-between gap-3"
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span className="font-bold font-mono text-sm text-slate-100">{stop.name}</span>
                    <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-amber-950 text-amber-300 border border-amber-800">
                      ★ {stop.rating}
                    </span>
                  </div>
                  <p className="text-xs text-slate-400 font-mono">{stop.type}</p>
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {stop.amenities.map((am: string, i: number) => (
                      <span
                        key={i}
                        className="px-2 py-0.5 rounded-md text-[10px] font-mono bg-slate-950 text-slate-400 border border-slate-800"
                      >
                        {am}
                      </span>
                    ))}
                  </div>
                </div>

                {/* Distance & 1-Click Navigation */}
                <div className="flex md:flex-col items-end justify-between md:justify-center gap-2 border-t md:border-t-0 pt-2 md:pt-0 border-slate-800">
                  <div className="text-right font-mono text-xs">
                    <span className="text-amber-400 font-bold text-sm">{stop.distance_km} km</span>
                    <span className="text-slate-500 text-[10px] block">ETA ~{stop.eta_minutes} mins</span>
                  </div>
                  <a
                    href={stop.navigation_url}
                    target="_blank"
                    rel="noreferrer"
                    className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-amber-500 hover:bg-amber-400 text-slate-950 font-mono text-xs font-bold transition-all shadow-md shadow-amber-500/20"
                  >
                    <Navigation className="w-3.5 h-3.5" />
                    <span>NAVIGATE</span>
                  </a>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  )
}
