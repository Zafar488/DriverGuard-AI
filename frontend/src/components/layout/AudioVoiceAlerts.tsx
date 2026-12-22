import React, { useEffect, useState } from 'react'
import { Volume2, VolumeX, ShieldAlert, Sparkles, Play } from 'lucide-react'
import { useDriveGuardStore } from '../../store/useDriveGuardStore'
import { AudioLanguageMode } from '../../services/audioPlayer'

export const AudioVoiceAlerts: React.FC = () => {
  const {
    voiceMuted,
    setVoiceMuted,
    activeAlerts,
    triggerSpokenAlert,
    lastAlertSpoken,
    languageMode,
    setLanguageMode,
    testAudioCue,
  } = useDriveGuardStore()

  const [testing, setTesting] = useState(false)

  const handleTestSound = async () => {
    setTesting(true)
    await testAudioCue('alert_drowsy')
    setTimeout(() => setTesting(false), 2000)
  }

  return (
    <div className="flex items-center gap-2.5">
      {/* Active Spoken Toast */}
      {lastAlertSpoken && (
        <div className="hidden xl:flex items-center gap-2 px-3 py-1 rounded-full bg-cyan-950/80 border border-cyan-800 text-xs text-cyan-300 font-mono animate-pulse">
          <ShieldAlert className="w-3.5 h-3.5 text-cyan-400" />
          <span className="truncate max-w-xs">{lastAlertSpoken}</span>
        </div>
      )}

      {/* Language Mode Selector */}
      <div className="hidden sm:flex items-center bg-slate-900 border border-slate-800 rounded-lg p-0.5 text-[11px] font-mono">
        {(['dual', 'en', 'ur'] as AudioLanguageMode[]).map((mode) => (
          <button
            key={mode}
            onClick={() => setLanguageMode(mode)}
            className={`px-2 py-1 rounded-md transition-all uppercase ${
              languageMode === mode
                ? 'bg-cyan-600 text-white font-bold shadow-sm'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            {mode === 'dual' ? 'Dual (EN+UR)' : mode === 'en' ? 'EN' : 'UR'}
          </button>
        ))}
      </div>

      {/* One-Click Sound Tester Button */}
      <button
        onClick={handleTestSound}
        disabled={testing}
        className="flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-slate-700/80 text-cyan-300 hover:text-cyan-200 font-mono text-xs font-semibold transition-all shadow-sm"
        title="Test speaker and voice pronunciation with alert_drowsy.wav"
      >
        <Play className="w-3 h-3 fill-cyan-400 text-cyan-400" />
        <span className="hidden md:inline">{testing ? 'PLAYING...' : 'TEST VOICE'}</span>
      </button>

      {/* Persistent Voice Warnings Mute/Unmute */}
      <button
        onClick={() => setVoiceMuted(!voiceMuted)}
        className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold tracking-wide transition-all border font-mono ${
          voiceMuted
            ? 'bg-rose-950/60 border-rose-800 text-rose-300 hover:bg-rose-900/60'
            : 'bg-emerald-950/60 border-emerald-700 text-emerald-300 hover:bg-emerald-900/60'
        }`}
        title={voiceMuted ? 'Unmute In-Cabin Audio Voice Alerts' : 'Mute In-Cabin Audio Voice Alerts'}
      >
        {voiceMuted ? <VolumeX className="w-4 h-4 text-rose-400" /> : <Volume2 className="w-4 h-4 text-emerald-400 animate-pulse" />}
        <span className="hidden sm:inline">{voiceMuted ? 'MUTED' : 'VOICE ACTIVE'}</span>
      </button>
    </div>
  )
}
