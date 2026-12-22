import { create } from 'zustand'
import { audioEngine, AudioLanguageMode } from '../services/audioPlayer'

export interface TelemetryPoint {
  time: string
  speed_kmh: number
  acceleration_ms2: number
  steering_angle: number
  pattern_detected: string
}

export interface IncidentItem {
  incident_id: string
  vehicle_id: string
  event_id?: string
  severity: 'INFO' | 'WARN' | 'HIGH' | 'CRITICAL'
  status: 'NEW' | 'ACKNOWLEDGED' | 'IN_PROGRESS' | 'RESOLVED' | 'CLOSED'
  description: string
  blackbox_path?: string
  latitude?: number
  longitude?: number
  notes?: string
  created_at: string
}

export interface GeofenceItem {
  geofence_id: string
  name: string
  vehicle_id?: string
  fence_type: 'CIRCLE' | 'POLYGON'
  coordinates_json: any
  active: boolean
}

export interface AlertItem {
  type: string
  severity: string
  message: string
  audio_cue: string
  spoken_urdu: string
}

interface DriveGuardStore {
  // Vehicle & Cockpit
  vehicleId: string
  perclos: number
  eyeClosureSeconds: number
  blinkRate: number
  isYawning: boolean
  yawnDuration: number
  sessionYawns: number
  phoneDetected: boolean
  seatbeltFastened: boolean
  smokingDetected: boolean
  recklessDetected: boolean
  drowsinessState: string
  ear: number
  mar: number
  yaw: number
  pitch: number
  roll: number
  gazeDistracted: boolean
  gazeDuration: number
  faceBox: [number, number, number, number] | null
  leftEyeBox: [number, number, number, number] | null
  rightEyeBox: [number, number, number, number] | null
  mouthBox: [number, number, number, number] | null
  authStatus: 'AUTHORIZED' | 'UNAUTHORIZED' | 'SCANNING' | 'NO_FACE'
  ignitionUnlocked: boolean
  driverName: string | null
  authConfidence: number
  aiInferenceActive: boolean
  speedKmh: number
  accelerationMs2: number
  riskScore: number
  riskLevel: string
  riskColor: string
  activeAlerts: AlertItem[]

  // Voice Guidance & Cooldowns
  voiceMuted: boolean
  languageMode: AudioLanguageMode
  lastAlertSpoken: string | null
  setVoiceMuted: (muted: boolean) => void
  setLanguageMode: (mode: AudioLanguageMode) => void
  triggerSpokenAlert: (cueKey: string, phrase?: string) => Promise<boolean>
  testAudioCue: (cueKey: string) => Promise<boolean>

  // Telemetry Chart State
  telemetryHistory: TelemetryPoint[]
  addTelemetryPoint: (pt: TelemetryPoint) => void
  setTelemetryHistory: (pts: TelemetryPoint[]) => void

  // Incidents
  incidents: IncidentItem[]
  selectedIncident: IncidentItem | null
  setIncidents: (items: IncidentItem[]) => void
  setSelectedIncident: (item: IncidentItem | null) => void

  // GPS & Map
  currentLat: number
  currentLng: number
  routeHistory: [number, number][]
  geofences: GeofenceItem[]
  setGPS: (lat: number, lng: number, speed?: number) => void
  setRouteHistory: (pts: [number, number][]) => void
  setGeofences: (fences: GeofenceItem[]) => void

  // Copilot & Chat
  copilotMessages: { sender: 'driver' | 'copilot' | 'system'; text: string; time: string }[]
  addCopilotMessage: (sender: 'driver' | 'copilot' | 'system', text: string) => void

  // Actions
  updateCockpitState: (partial: Partial<DriveGuardStore>) => void
}

export const useDriveGuardStore = create<DriveGuardStore>((set, get) => ({
  vehicleId: 'DG-001',
  perclos: 0.08,
  eyeClosureSeconds: 0.0,
  blinkRate: 18.0,
  isYawning: false,
  yawnDuration: 0.0,
  sessionYawns: 1,
  phoneDetected: false,
  seatbeltFastened: true,
  smokingDetected: false,
  recklessDetected: false,
  drowsinessState: 'Awake',
  ear: 0.31,
  mar: 0.20,
  yaw: 0.0,
  pitch: 0.0,
  roll: 0.0,
  gazeDistracted: false,
  gazeDuration: 0.0,
  faceBox: null,
  leftEyeBox: null,
  rightEyeBox: null,
  mouthBox: null,
  authStatus: 'NO_FACE',
  ignitionUnlocked: false,
  driverName: null,
  authConfidence: 0.0,
  aiInferenceActive: false,
  speedKmh: 78.5,
  accelerationMs2: 0.12,
  riskScore: 14.0,
  riskLevel: 'NORMAL',
  riskColor: '#10b981',
  activeAlerts: [],

  voiceMuted: false,
  languageMode: 'dual',
  lastAlertSpoken: null,

  setVoiceMuted: (muted) => {
    audioEngine.setMuted(muted)
    set({ voiceMuted: muted })
  },

  setLanguageMode: (mode) => {
    audioEngine.setLanguageMode(mode)
    set({ languageMode: mode })
  },

  triggerSpokenAlert: async (cueKey, phrase) => {
    const { voiceMuted } = get()
    if (voiceMuted) return false

    set({ lastAlertSpoken: phrase || cueKey })
    return await audioEngine.playAlert(cueKey, phrase)
  },

  testAudioCue: async (cueKey) => {
    audioEngine.unlockAudioContext()
    return await audioEngine.playAlert(cueKey)
  },

  telemetryHistory: [],
  addTelemetryPoint: (pt) =>
    set((state) => ({
      telemetryHistory: [...state.telemetryHistory.slice(-40), pt],
      speedKmh: pt.speed_kmh,
      accelerationMs2: pt.acceleration_ms2,
    })),
  setTelemetryHistory: (pts) => set({ telemetryHistory: pts }),

  incidents: [],
  selectedIncident: null,
  setIncidents: (items) => set({ incidents: items }),
  setSelectedIncident: (item) => set({ selectedIncident: item }),

  currentLat: 33.6844,
  currentLng: 73.0479,
  routeHistory: [
    [33.6844, 73.0479],
    [33.6700, 73.0400],
    [33.6550, 73.0320],
    [33.6400, 73.0240],
    [33.6200, 73.0150],
  ],
  geofences: [],
  setGPS: (lat, lng, speed) =>
    set((state) => ({
      currentLat: lat,
      currentLng: lng,
      speedKmh: speed !== undefined ? speed : state.speedKmh,
      routeHistory: [...state.routeHistory, [lat, lng]],
    })),
  setRouteHistory: (pts) => set({ routeHistory: pts }),
  setGeofences: (fences) => set({ geofences: fences }),

  copilotMessages: [
    {
      sender: 'copilot',
      text: 'DriveGuard AI Copilot active. Your road focus is being safeguarded. Safe travels!',
      time: '08:30',
    },
  ],
  addCopilotMessage: (sender, text) =>
    set((state) => ({
      copilotMessages: [
        ...state.copilotMessages,
        {
          sender,
          text,
          time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
      ],
    })),

  updateCockpitState: (partial) => set((state) => ({ ...state, ...partial })),
}))
