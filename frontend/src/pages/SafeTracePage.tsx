import React from 'react'
import { MapPin } from 'lucide-react'
import { FleetMap } from '../components/safetrace/FleetMap'
import { BlackboxPlayer } from '../components/safetrace/BlackboxPlayer'

export const SafeTracePage: React.FC = () => {
  return (
    <div className="space-y-8">
      {/* Header */}
      <div>
        <h2 className="text-xl font-bold font-mono text-slate-100 flex items-center gap-2.5">
          <MapPin className="w-6 h-6 text-cyan-400" />
          SAFETRACE ROUTE INTELLIGENCE, GEOFENCING & BLACKBOX REVIEW
        </h2>
        <p className="text-xs text-slate-400 font-mono">
          Interactive highway telemetry breadcrumbs, polygonal geofences, and 15s MP4 circular buffer player
        </p>
      </div>

      {/* Fleet Map */}
      <FleetMap />

      {/* Blackbox Player & Incident Archive */}
      <BlackboxPlayer />
    </div>
  )
}
