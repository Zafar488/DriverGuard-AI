import React, { useState, useEffect } from 'react'
import {
  Play,
  Film,
  Download,
  CheckCircle,
  Clock,
  AlertCircle,
  FileText,
  MapPin,
  Activity,
  Send,
} from 'lucide-react'
import { api } from '../../services/api'
import { IncidentItem, useDriveGuardStore } from '../../store/useDriveGuardStore'

export const BlackboxPlayer: React.FC = () => {
  const { vehicleId } = useDriveGuardStore()
  const [incidents, setIncidents] = useState<IncidentItem[]>([])
  const [selectedIncident, setSelectedIncident] = useState<IncidentItem | null>(null)
  const [filterStatus, setFilterStatus] = useState<string>('ALL')
  const [noteInput, setNoteInput] = useState<string>('')
  const [updatingStatus, setUpdatingStatus] = useState<boolean>(false)

  const fetchIncidents = async () => {
    try {
      const data = await api.getIncidents(vehicleId, filterStatus)
      if (Array.isArray(data)) {
        setIncidents(data)
        if (!selectedIncident && data.length > 0) {
          setSelectedIncident(data[0])
        }
      }
    } catch (e) {
      console.error(e)
    }
  }

  useEffect(() => {
    fetchIncidents()
  }, [vehicleId, filterStatus])

  const handleUpdateStatus = async (newStatus: string) => {
    if (!selectedIncident) return
    setUpdatingStatus(true)
    try {
      const updated = await api.updateIncident(selectedIncident.incident_id, {
        status: newStatus,
        notes: noteInput ? `${selectedIncident.notes || ''}\n[DISPATCH]: ${noteInput}` : undefined,
      })
      setSelectedIncident(updated)
      setNoteInput('')
      await fetchIncidents()
    } catch (e) {
      console.error(e)
    } finally {
      setUpdatingStatus(false)
    }
  }

  const getSeverityBadge = (sev: string) => {
    switch (sev) {
      case 'CRITICAL':
        return 'bg-rose-950 text-rose-300 border-rose-800'
      case 'HIGH':
        return 'bg-orange-950 text-orange-300 border-orange-800'
      case 'WARN':
        return 'bg-amber-950 text-amber-300 border-amber-800'
      default:
        return 'bg-slate-800 text-slate-300 border-slate-700'
    }
  }

  return (
    <div className="space-y-6">
      {/* Header and Status Filters */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h3 className="text-base font-bold font-mono text-slate-100 flex items-center gap-2">
            <Film className="w-5 h-5 text-cyan-400" />
            BLACKBOX CIRCULAR DASHCAM ARCHIVE (15-SECOND MP4 CLIPS)
          </h3>
          <p className="text-xs text-slate-400 font-mono">
            Synchronized 10s pre-event + 5s post-event incident recordings with burned-in telemetry
          </p>
        </div>

        {/* Filter Pills */}
        <div className="flex items-center gap-1.5 bg-slate-900/80 p-1 rounded-xl border border-slate-800 text-xs font-mono">
          {['ALL', 'NEW', 'IN_PROGRESS', 'RESOLVED', 'CLOSED'].map((st) => (
            <button
              key={st}
              onClick={() => setFilterStatus(st)}
              className={`px-3 py-1 rounded-lg transition-all ${
                filterStatus === st
                  ? 'bg-cyan-500/20 text-cyan-400 border border-cyan-500/40 font-bold'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              {st}
            </button>
          ))}
        </div>
      </div>

      {/* Main Review Grid: Player on Left, Incidents List on Right */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Video Player & Telemetry Snapshot */}
        <div className="lg:col-span-7 space-y-4">
          <div className="rounded-2xl overflow-hidden bg-slate-950 border border-slate-800 shadow-2xl relative">
            {selectedIncident ? (
              <video
                key={selectedIncident.incident_id}
                controls
                autoPlay
                loop
                className="w-full aspect-video bg-black object-contain"
                src={`/api/incidents/${selectedIncident.incident_id}/blackbox`}
              />
            ) : (
              <div className="w-full aspect-video flex flex-col items-center justify-center text-slate-500 font-mono text-xs">
                <Film className="w-8 h-8 mb-2 text-slate-600" />
                <span>Select an incident from the log to replay Blackbox clip</span>
              </div>
            )}
          </div>

          {/* Telemetry Snapshot Details */}
          {selectedIncident && (
            <div className="p-4 rounded-xl bg-slate-900/70 border border-slate-800 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-mono font-bold text-slate-300">INCIDENT TELEMETRY SNAPSHOT</span>
                <span className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold border ${getSeverityBadge(selectedIncident.severity)}`}>
                  {selectedIncident.severity}
                </span>
              </div>

              <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs font-mono">
                <div className="p-2.5 rounded-lg bg-slate-950/60 border border-slate-800/80">
                  <span className="text-[10px] text-slate-400">EVENT ID</span>
                  <div className="font-bold text-slate-200 truncate">{selectedIncident.event_id || 'ev_102'}</div>
                </div>
                <div className="p-2.5 rounded-lg bg-slate-950/60 border border-slate-800/80">
                  <span className="text-[10px] text-slate-400">REASON</span>
                  <div className="font-bold text-cyan-400">{selectedIncident.description}</div>
                </div>
                <div className="p-2.5 rounded-lg bg-slate-950/60 border border-slate-800/80">
                  <span className="text-[10px] text-slate-400">LAT / LON</span>
                  <div className="font-bold text-slate-300">
                    {selectedIncident.latitude?.toFixed(4)}, {selectedIncident.longitude?.toFixed(4)}
                  </div>
                </div>
                <div className="p-2.5 rounded-lg bg-slate-950/60 border border-slate-800/80">
                  <span className="text-[10px] text-slate-400">STATUS</span>
                  <div className="font-bold text-emerald-400">{selectedIncident.status}</div>
                </div>
              </div>

              {selectedIncident.notes && (
                <div className="p-2.5 rounded-lg bg-slate-950/80 border border-slate-800 text-xs font-mono text-slate-300">
                  <span className="text-slate-400 font-bold block mb-1">DISPATCH LOG & NOTES:</span>
                  <p className="whitespace-pre-line">{selectedIncident.notes}</p>
                </div>
              )}

              {/* Status Update & Note Action Controls */}
              <div className="pt-2 border-t border-slate-800/80 flex flex-wrap items-center gap-2">
                <input
                  type="text"
                  placeholder="Add dispatcher follow-up note..."
                  value={noteInput}
                  onChange={(e) => setNoteInput(e.target.value)}
                  className="flex-1 bg-slate-950 border border-slate-700/80 rounded-lg px-3 py-1.5 text-xs font-mono text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-cyan-500"
                />
                <button
                  onClick={() => handleUpdateStatus('ACKNOWLEDGED')}
                  disabled={updatingStatus}
                  className="px-2.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-mono font-medium transition-all"
                >
                  ACKNOWLEDGE
                </button>
                <button
                  onClick={() => handleUpdateStatus('IN_PROGRESS')}
                  disabled={updatingStatus}
                  className="px-2.5 py-1.5 rounded-lg bg-amber-950/60 hover:bg-amber-900/80 text-amber-300 border border-amber-800 text-xs font-mono font-medium transition-all"
                >
                  INVESTIGATE
                </button>
                <button
                  onClick={() => handleUpdateStatus('RESOLVED')}
                  disabled={updatingStatus}
                  className="px-2.5 py-1.5 rounded-lg bg-emerald-950/60 hover:bg-emerald-900/80 text-emerald-300 border border-emerald-800 text-xs font-mono font-medium transition-all"
                >
                  RESOLVE
                </button>
                <a
                  href={`/api/incidents/${selectedIncident.incident_id}/blackbox`}
                  download
                  className="px-2.5 py-1.5 rounded-lg bg-cyan-950/60 hover:bg-cyan-900/80 text-cyan-300 border border-cyan-800 text-xs font-mono font-medium transition-all flex items-center gap-1"
                >
                  <Download className="w-3 h-3" />
                  <span>DOWNLOAD MP4</span>
                </a>
              </div>
            </div>
          )}
        </div>

        {/* Right: Incident List */}
        <div className="lg:col-span-5 space-y-3">
          <div className="p-3.5 rounded-xl bg-slate-900/60 border border-slate-800 flex items-center justify-between">
            <span className="text-xs font-mono font-bold text-slate-300">
              LOGGED INCIDENTS ({incidents.length})
            </span>
            <button
              onClick={fetchIncidents}
              className="text-[11px] font-mono text-cyan-400 hover:underline"
            >
              REFRESH
            </button>
          </div>

          <div className="space-y-2 max-h-[560px] overflow-y-auto pr-1">
            {incidents.length === 0 ? (
              <div className="p-8 text-center text-slate-500 font-mono text-xs rounded-xl bg-slate-900/30 border border-slate-800">
                No incidents match filter "{filterStatus}".
              </div>
            ) : (
              incidents.map((inc) => {
                const isSelected = selectedIncident?.incident_id === inc.incident_id
                return (
                  <div
                    key={inc.incident_id}
                    onClick={() => setSelectedIncident(inc)}
                    className={`p-3 rounded-xl border transition-all cursor-pointer ${
                      isSelected
                        ? 'bg-slate-900 border-cyan-500/80 shadow-md shadow-cyan-500/10'
                        : 'bg-slate-900/40 border-slate-800 hover:bg-slate-900/70 hover:border-slate-700'
                    }`}
                  >
                    <div className="flex items-center justify-between mb-1.5">
                      <span className="text-xs font-bold font-mono text-slate-200">
                        {inc.description}
                      </span>
                      <span
                        className={`px-1.5 py-0.5 rounded text-[9px] font-mono font-bold border ${getSeverityBadge(
                          inc.severity
                        )}`}
                      >
                        {inc.severity}
                      </span>
                    </div>

                    <p className="text-[11px] text-slate-400 line-clamp-2 font-mono mb-2">
                      {inc.notes || 'Autonomous incident capture recorded.'}
                    </p>

                    <div className="flex items-center justify-between text-[10px] font-mono text-slate-500">
                      <span>{new Date(inc.created_at).toLocaleTimeString()}</span>
                      <span className="text-cyan-400 flex items-center gap-1">
                        <Play className="w-3 h-3 fill-cyan-400" />
                        REPLAY 15s MP4
                      </span>
                    </div>
                  </div>
                )
              })
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
