const API_BASE = '/api'

export const api = {
  // Health
  getHealth: async () => {
    const res = await fetch(`${API_BASE}/health`)
    return res.json()
  },

  // Cockpit
  getCockpitState: async () => {
    const res = await fetch(`${API_BASE}/cockpit/state`)
    return res.json()
  },

  updateCockpitState: async (data: any) => {
    const res = await fetch(`${API_BASE}/cockpit/update`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    })
    return res.json()
  },

  injectAnomaly: async (type: string) => {
    const res = await fetch(`${API_BASE}/cockpit/inject-anomaly?anomaly_type=${encodeURIComponent(type)}`, {
      method: 'POST',
    })
    return res.json()
  },

  inferFrame: async (imageBase64: string, vehicleId = 'DG-001', speedKmh?: number) => {
    const res = await fetch(`${API_BASE}/cockpit/infer-frame`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ image_base64: imageBase64, vehicle_id: vehicleId, speed_kmh: speedKmh }),
    })
    return res.json()
  },

  trainOwnerFaceId: async () => {
    const res = await fetch(`${API_BASE}/cockpit/train-owner-faceid`, {
      method: 'POST',
    })
    return res.json()
  },

  // Incidents
  getIncidents: async (vehicleId = 'DG-001', status?: string) => {
    const url = status && status !== 'ALL'
      ? `${API_BASE}/incidents?vehicle_id=${vehicleId}&status=${status}`
      : `${API_BASE}/incidents?vehicle_id=${vehicleId}`
    const res = await fetch(url)
    return res.json()
  },

  createIncident: async (incident: any) => {
    const res = await fetch(`${API_BASE}/incidents`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(incident),
    })
    return res.json()
  },

  updateIncident: async (incidentId: string, data: { status?: string; notes?: string }) => {
    const res = await fetch(`${API_BASE}/incidents/${incidentId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    })
    return res.json()
  },

  getBlackboxList: async () => {
    const res = await fetch(`${API_BASE}/incidents/blackbox/list`)
    return res.json()
  },

  // GPS & Geofences
  getLatestGPS: async (vehicleId = 'DG-001') => {
    const res = await fetch(`${API_BASE}/gps/${vehicleId}/latest`)
    return res.json()
  },

  getGPSHistory: async (vehicleId = 'DG-001', limit = 100) => {
    const res = await fetch(`${API_BASE}/gps/${vehicleId}/history?limit=${limit}`)
    return res.json()
  },

  logGPS: async (payload: { vehicle_id: string; latitude: number; longitude: number; speed_kmh?: number }) => {
    const res = await fetch(`${API_BASE}/gps/location`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
    return res.json()
  },

  getGeofences: async () => {
    const res = await fetch(`${API_BASE}/geofences`)
    return res.json()
  },

  createGeofence: async (data: any) => {
    const res = await fetch(`${API_BASE}/geofences`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    })
    return res.json()
  },

  deleteGeofence: async (geofenceId: string) => {
    const res = await fetch(`${API_BASE}/geofences/${geofenceId}`, {
      method: 'DELETE',
    })
    return res.json()
  },

  // Reports
  getTripSummary: async (params: { drowsy_count?: number; yawn_count?: number; distraction_count?: number; seatbelt_violations?: number }) => {
    const q = new URLSearchParams()
    if (params.drowsy_count !== undefined) q.append('drowsy_count', String(params.drowsy_count))
    if (params.yawn_count !== undefined) q.append('yawn_count', String(params.yawn_count))
    if (params.distraction_count !== undefined) q.append('distraction_count', String(params.distraction_count))
    if (params.seatbelt_violations !== undefined) q.append('seatbelt_violations', String(params.seatbelt_violations))

    const res = await fetch(`${API_BASE}/reports/trip-summary?${q.toString()}`)
    return res.json()
  },

  exportTripPDF: async (tripData: any) => {
    const res = await fetch(`${API_BASE}/reports/trip-summary/pdf`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(tripData),
    })
    if (!res.ok) throw new Error('PDF generation failed')
    return res.blob()
  },

  // Notifications & Telegram
  sendTelegramTest: async (payload: any) => {
    const res = await fetch(`${API_BASE}/notifications/telegram/test`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
    return res.json()
  },

  sendEmailTest: async (recipient: string) => {
    const res = await fetch(`${API_BASE}/notifications/test`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ recipient }),
    })
    return res.json()
  },

  getNotifications: async () => {
    const res = await fetch(`${API_BASE}/notifications`)
    return res.json()
  },

  // Copilot
  copilotChat: async (payload: { message: string; session_id?: string; context?: { risk_score: number; speed_kmh: number } }) => {
    const res = await fetch(`${API_BASE}/copilot/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
    return res.json()
  },

  getCopilotQuiz: async () => {
    const res = await fetch(`${API_BASE}/copilot/quiz`)
    return res.json()
  },

  verifyQuizAnswer: async (quizId: string, answer: string) => {
    const res = await fetch(`${API_BASE}/copilot/verify-answer`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ quiz_id: quizId, user_answer: answer }),
    })
    return res.json()
  },

  // POI & Rest Stops
  getNearbyRestStops: async (lat: number, lng: number, speed: number) => {
    const res = await fetch(`${API_BASE}/poi/recommendations?latitude=${lat}&longitude=${lng}&current_speed_kmh=${speed}`)
    return res.json()
  },

  getBreakStatus: async (score: number, continuousDrivingMinutes: number) => {
    const res = await fetch(`${API_BASE}/poi/break-status?safety_score=${score}&continuous_driving_minutes=${continuousDrivingMinutes}`)
    return res.json()
  }
}
