import React, { useState, useEffect } from 'react'
import {
  Send,
  AlertTriangle,
  Mail,
  CheckCircle,
  ExternalLink,
  ShieldAlert,
  Bot,
  RefreshCw,
  Smartphone,
} from 'lucide-react'
import { api } from '../services/api'
import { useDriveGuardStore } from '../store/useDriveGuardStore'

export const EmergencyPage: React.FC = () => {
  const { vehicleId, speedKmh, currentLat, currentLng } = useDriveGuardStore()
  const [botStatus, setBotStatus] = useState<string>('CHECKING...')
  const [isConfigured, setIsConfigured] = useState<boolean>(false)
  const [chatId, setChatId] = useState<string>('-10023456789')
  const [notifications, setNotifications] = useState<any[]>([])
  const [sendingTelegram, setSendingTelegram] = useState<boolean>(false)
  const [sendingEmail, setSendingEmail] = useState<boolean>(false)
  const [testResult, setTestResult] = useState<any | null>(null)

  const loadNotifications = async () => {
    try {
      const data = await api.getNotifications()
      setBotStatus(data.bot_status || 'ACTIVE')
      setIsConfigured(data.is_configured || false)
      setChatId(data.chat_id || '-10023456789')
      setNotifications(data.notifications || [])
    } catch (e) {
      console.error(e)
    }
  }

  useEffect(() => {
    loadNotifications()
  }, [])

  const handleSendTelegramTest = async () => {
    setSendingTelegram(true)
    setTestResult(null)
    try {
      const res = await api.sendTelegramTest({
        vehicle_id: vehicleId,
        event_type: 'CONTINUOUS_EYE_CLOSURE',
        detail: `Eyes closed continuously for 3.2s on Motorway M-2 (Speed: ${speedKmh.toFixed(0)} km/h)`,
        speed_kmh: speedKmh,
        latitude: currentLat,
        longitude: currentLng,
      })
      setTestResult(res)
      await loadNotifications()
    } catch (e: any) {
      setTestResult({ status: 'ERROR', error: e.message })
    } finally {
      setSendingTelegram(false)
    }
  }

  const handleSendEmailTest = async () => {
    setSendingEmail(true)
    setTestResult(null)
    try {
      const res = await api.sendEmailTest('fleet-safety@driveguard.enterprise.ai')
      setTestResult(res)
      await loadNotifications()
    } catch (e: any) {
      setTestResult({ status: 'ERROR', error: e.message })
    } finally {
      setSendingEmail(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div>
        <h2 className="text-xl font-bold font-mono text-slate-100 flex items-center gap-2.5">
          <ShieldAlert className="w-6 h-6 text-rose-500" />
          EMERGENCY DISPATCH & TELEGRAM BOT CONSOLE
        </h2>
        <p className="text-xs text-slate-400 font-mono">
          Instant multi-channel emergency broadcast with driver cabin snapshot & live GPS pin
        </p>
      </div>

      {/* Bot Status & Testing Card */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="p-5 rounded-2xl bg-slate-900/70 border border-slate-800 space-y-4 lg:col-span-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-mono font-bold text-slate-300 flex items-center gap-2">
              <Bot className="w-4 h-4 text-cyan-400" />
              TELEGRAM EMERGENCY CLOUD BOT
            </span>
            <span
              className={`px-3 py-1 rounded-full text-xs font-mono font-bold border ${
                isConfigured
                  ? 'bg-emerald-950/80 border-emerald-600 text-emerald-300'
                  : 'bg-amber-950/80 border-amber-600 text-amber-300'
              }`}
            >
              {botStatus}
            </span>
          </div>

          <p className="text-xs text-slate-400 font-mono leading-relaxed">
            When fused safety risk enters <strong className="text-rose-400">CRITICAL DANGER</strong> (e.g. continuous eye closure &ge; 3.0s or extreme telemetry deceleration), the edge system automatically sends an emergency push notification with a direct JPEG cabin snapshot and Google Maps navigation pin.
          </p>

          <div className="p-3.5 rounded-xl bg-slate-950/80 border border-slate-800 font-mono text-xs space-y-1.5">
            <div className="flex justify-between">
              <span className="text-slate-500">Destination Chat / Channel:</span>
              <span className="text-cyan-400 font-bold">{chatId}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Incident Vehicle:</span>
              <span className="text-slate-300 font-bold">{vehicleId}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Live GPS Coordinates:</span>
              <span className="text-slate-300">{currentLat.toFixed(5)}, {currentLng.toFixed(5)}</span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-2">
            <button
              onClick={handleSendTelegramTest}
              disabled={sendingTelegram}
              className="flex items-center gap-2 px-4 py-2 rounded-xl bg-gradient-to-r from-rose-600 to-red-600 hover:from-rose-500 hover:to-red-500 text-white font-mono text-xs font-bold transition-all shadow-lg shadow-rose-600/30"
            >
              <Send className="w-4 h-4" />
              <span>{sendingTelegram ? 'DISPATCHING...' : 'SEND TELEGRAM TEST DISPATCH'}</span>
            </button>

            <button
              onClick={handleSendEmailTest}
              disabled={sendingEmail}
              className="flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 font-mono text-xs font-medium border border-slate-700 transition-all"
            >
              <Mail className="w-4 h-4" />
              <span>{sendingEmail ? 'DISPATCHING EMAIL...' : 'TEST EMAIL ALERT'}</span>
            </button>

            <button
              onClick={loadNotifications}
              className="p-2 rounded-xl bg-slate-900 hover:bg-slate-800 text-slate-400 hover:text-slate-200 border border-slate-800 transition-all"
              title="Refresh log"
            >
              <RefreshCw className="w-4 h-4" />
            </button>
          </div>

          {/* Test Dispatch Result Card */}
          {testResult && (
            <div className="p-4 rounded-xl bg-slate-950 border border-cyan-800/80 space-y-2">
              <div className="flex items-center gap-2 text-xs font-mono font-bold text-cyan-400">
                <CheckCircle className="w-4 h-4 text-emerald-400" />
                <span>ALERT DISPATCH ACKNOWLEDGED ({testResult.status})</span>
              </div>
              {testResult.note && (
                <p className="text-[11px] font-mono text-amber-300">{testResult.note}</p>
              )}
              {testResult.caption && (
                <pre className="p-3 rounded bg-slate-900/90 text-[10px] font-mono text-slate-300 overflow-x-auto whitespace-pre-wrap">
                  {testResult.caption}
                </pre>
              )}
            </div>
          )}
        </div>

        {/* Payload Preview Mock Phone */}
        <div className="p-5 rounded-2xl bg-slate-900/70 border border-slate-800 flex flex-col justify-between">
          <div>
            <span className="text-xs font-mono font-bold text-slate-300 block mb-3 flex items-center gap-2">
              <Smartphone className="w-4 h-4 text-emerald-400" />
              TELEGRAM CLIENT PREVIEW
            </span>
            <div className="p-3 rounded-xl bg-[#17212b] border border-[#242f3d] font-mono text-[11px] space-y-2 text-slate-200">
              <div className="flex items-center gap-2 text-rose-400 font-bold">
                <AlertTriangle className="w-4 h-4" />
                <span>DRIVEGUARD EMERGENCY</span>
              </div>
              <div className="rounded overflow-hidden bg-slate-950 p-2 text-center text-[10px] text-slate-500 border border-slate-800">
                [PHOTO: CABIN SNAPSHOT WITH HUD OVERLAYS]
              </div>
              <div className="text-[10px] leading-relaxed text-slate-300 space-y-1">
                <div>🚘 <strong>Vehicle:</strong> {vehicleId}</div>
                <div>⚠️ <strong>Severity:</strong> CRITICAL</div>
                <div>⚡ <strong>Event:</strong> CONTINUOUS_EYE_CLOSURE</div>
                <div>🏎️ <strong>Speed:</strong> {speedKmh.toFixed(0)} km/h</div>
                <div>
                  📍{' '}
                  <a
                    href={`https://maps.google.com/?q=${currentLat},${currentLng}`}
                    target="_blank"
                    rel="noreferrer"
                    className="text-cyan-400 underline"
                  >
                    Open Live GPS Google Maps Pin
                  </a>
                </div>
              </div>
            </div>
          </div>
          <span className="text-[10px] font-mono text-slate-500 mt-4 block text-center">
            Standard Telegram 256-bit Cloud Protocol
          </span>
        </div>
      </div>

      {/* Dispatched Notifications Log Table */}
      <div className="p-5 rounded-2xl bg-slate-900/70 border border-slate-800 space-y-4">
        <span className="text-xs font-mono font-bold text-slate-300">
          DISPATCH AUDIT LOG ({notifications.length} EVENTS)
        </span>

        <div className="overflow-x-auto">
          <table className="w-full text-left font-mono text-xs">
            <thead>
              <tr className="border-b border-slate-800 text-slate-400">
                <th className="pb-2">NOTIFICATION ID</th>
                <th className="pb-2">CHANNEL</th>
                <th className="pb-2">RECIPIENT</th>
                <th className="pb-2">STATUS</th>
                <th className="pb-2">TIMESTAMP</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60 text-slate-300">
              {notifications.length === 0 ? (
                <tr>
                  <td colSpan={5} className="py-4 text-center text-slate-500">
                    No emergency notifications dispatched yet.
                  </td>
                </tr>
              ) : (
                notifications.map((n) => (
                  <tr key={n.notification_id} className="hover:bg-slate-900/50">
                    <td className="py-2.5 font-bold text-cyan-400">{n.notification_id}</td>
                    <td className="py-2.5">{n.channel}</td>
                    <td className="py-2.5 truncate max-w-xs">{n.recipient}</td>
                    <td className="py-2.5">
                      <span className="px-2 py-0.5 rounded text-[10px] font-bold bg-emerald-950 text-emerald-300 border border-emerald-800">
                        {n.status}
                      </span>
                    </td>
                    <td className="py-2.5 text-slate-400">
                      {new Date(n.timestamp).toLocaleString()}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
