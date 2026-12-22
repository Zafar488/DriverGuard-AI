import React, { useEffect, useState } from 'react'
import { MapContainer, TileLayer, Marker, Polyline, Circle, Popup } from 'react-leaflet'
import L from 'leaflet'
import { MapPin, Navigation, ShieldCheck, AlertTriangle } from 'lucide-react'
import { useDriveGuardStore } from '../../store/useDriveGuardStore'
import { api } from '../../services/api'

// Leaflet custom icons
const truckIcon = L.divIcon({
  html: `<div style="background:#06b6d4;width:34px;height:34px;border-radius:50%;display:flex;align-items:center;justify-content:center;border:3px solid #080c1a;box-shadow:0 0 15px rgba(6,182,212,0.8);">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2.5"><path d="M12 2L2 7v7c0 5.25 4.75 9.25 10 10 5.25-.75 10-4.75 10-10V7l-10-5z"/></svg>
         </div>`,
  className: 'custom-truck-pin',
  iconSize: [34, 34],
  iconAnchor: [17, 17],
})

const incidentIcon = L.divIcon({
  html: `<div style="background:#ef4444;width:26px;height:26px;border-radius:50%;display:flex;align-items:center;justify-content:center;border:2px solid #ffffff;box-shadow:0 0 12px rgba(239,68,68,0.9);">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="white"><circle cx="12" cy="12" r="10"/></svg>
         </div>`,
  className: 'custom-inc-pin',
  iconSize: [26, 26],
  iconAnchor: [13, 13],
})

const CARTO_API_KEY =
  (import.meta as any).env?.VITE_CARTO_API_KEY || 'cb1_55hf_1_4b0ce072b0b949d248fa40fd'
const CARTO_VOYAGER_URL = `https://basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}.png?key=${CARTO_API_KEY}`
const CARTO_DARK_URL = `https://basemaps.cartocdn.com/rastertiles/dark_all/{z}/{x}/{y}.png?key=${CARTO_API_KEY}`
const OSM_URL = 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png'

export const FleetMap: React.FC = () => {
  const { currentLat, currentLng, routeHistory, geofences, setGeofences, vehicleId, speedKmh } =
    useDriveGuardStore()
  const [incidents, setIncidents] = useState<any[]>([])
  const [mapTheme, setMapTheme] = useState<'voyager' | 'dark' | 'osm'>('voyager')

  useEffect(() => {
    // Load active geofences & incidents
    api.getGeofences().then((res) => {
      if (Array.isArray(res)) setGeofences(res)
    }).catch(console.error)

    api.getIncidents(vehicleId).then((res) => {
      if (Array.isArray(res)) setIncidents(res)
    }).catch(console.error)
  }, [vehicleId, setGeofences])

  return (
    <div className="relative rounded-2xl overflow-hidden border border-slate-800 h-[480px] w-full bg-slate-950">
      <MapContainer
        center={[currentLat, currentLng]}
        zoom={12}
        scrollWheelZoom={true}
        style={{ height: '100%', width: '100%', backgroundColor: '#090d1f' }}
      >
        {/* Authenticated Carto / OSM Tile Layer */}
        <TileLayer
          key={mapTheme}
          attribution={
            mapTheme === 'osm'
              ? '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
              : '&copy; <a href="https://carto.com/">CARTO</a>'
          }
          url={
            mapTheme === 'voyager'
              ? CARTO_VOYAGER_URL
              : mapTheme === 'dark'
              ? CARTO_DARK_URL
              : OSM_URL
          }
          subdomains={mapTheme === 'osm' ? 'abc' : ''}
          maxZoom={20}
        />

        {/* Driving Route Breadcrumbs */}
        {routeHistory.length > 1 && (
          <Polyline
            positions={routeHistory}
            pathOptions={{ color: '#06b6d4', weight: 4, opacity: 0.85, dashArray: '6, 6' }}
          />
        )}

        {/* Vehicle Marker */}
        <Marker position={[currentLat, currentLng]} icon={truckIcon}>
          <Popup className="custom-popup">
            <div className="p-1 font-mono text-xs text-slate-800">
              <strong className="text-cyan-600">{vehicleId} (Active)</strong>
              <br />
              Speed: {speedKmh.toFixed(1)} km/h
              <br />
              GPS: {currentLat.toFixed(4)}, {currentLng.toFixed(4)}
            </div>
          </Popup>
        </Marker>

        {/* Geofences */}
        {geofences.map((gf) => {
          const coords = gf.coordinates_json || {}
          if (gf.fence_type === 'CIRCLE' && coords.lat && coords.lng) {
            return (
              <Circle
                key={gf.geofence_id}
                center={[coords.lat, coords.lng]}
                radius={coords.radius_meters || 3500}
                pathOptions={{
                  color: '#10b981',
                  fillColor: '#10b981',
                  fillOpacity: 0.15,
                  weight: 2,
                }}
              >
                <Popup>
                  <div className="font-mono text-xs text-slate-800">
                    <strong>{gf.name}</strong>
                    <br />
                    Radius: {coords.radius_meters || 3500}m
                  </div>
                </Popup>
              </Circle>
            )
          }
          return null
        })}

        {/* Incidents Markers */}
        {incidents.map((inc) => {
          if (!inc.latitude || !inc.longitude) return null
          return (
            <Marker
              key={inc.incident_id}
              position={[inc.latitude, inc.longitude]}
              icon={incidentIcon}
            >
              <Popup>
                <div className="font-mono text-xs text-slate-800">
                  <strong className="text-rose-600">Incident: {inc.description}</strong>
                  <br />
                  Severity: {inc.severity}
                  <br />
                  Status: {inc.status}
                </div>
              </Popup>
            </Marker>
          )
        })}
      </MapContainer>

      {/* Map Style Switcher (Voyager vs Dark vs OpenStreetMap) */}
      <div className="absolute top-4 right-4 z-[1000] flex items-center p-1 rounded-xl bg-slate-950/90 backdrop-blur border border-slate-800 text-[11px] font-mono shadow-xl pointer-events-auto gap-1">
        <button
          onClick={() => setMapTheme('voyager')}
          className={`px-3 py-1 rounded-lg transition-all ${
            mapTheme === 'voyager'
              ? 'bg-cyan-600 text-white font-bold shadow-lg shadow-cyan-600/30'
              : 'text-slate-400 hover:text-slate-200'
          }`}
        >
          Carto Voyager
        </button>
        <button
          onClick={() => setMapTheme('dark')}
          className={`px-3 py-1 rounded-lg transition-all ${
            mapTheme === 'dark'
              ? 'bg-cyan-600 text-white font-bold shadow-lg shadow-cyan-600/30'
              : 'text-slate-400 hover:text-slate-200'
          }`}
        >
          Carto Dark
        </button>
        <button
          onClick={() => setMapTheme('osm')}
          className={`px-3 py-1 rounded-lg transition-all ${
            mapTheme === 'osm'
              ? 'bg-cyan-600 text-white font-bold shadow-lg shadow-cyan-600/30'
              : 'text-slate-400 hover:text-slate-200'
          }`}
        >
          OSM
        </button>
      </div>

      {/* Floating Map Legend Overlay */}
      <div className="absolute top-4 left-4 z-[1000] p-3 rounded-xl bg-slate-950/85 backdrop-blur border border-slate-800 text-xs font-mono space-y-2 pointer-events-auto shadow-xl">
        <span className="font-bold text-slate-200">SAFETRACE TELEMETRY OVERLAY</span>
        <div className="flex items-center gap-2 text-cyan-400">
          <span className="w-2.5 h-2.5 rounded-full bg-cyan-400 animate-pulse" />
          <span>Vehicle {vehicleId} ({speedKmh.toFixed(0)} km/h)</span>
        </div>
        <div className="flex items-center gap-2 text-emerald-400">
          <span className="w-2.5 h-2.5 rounded-full bg-emerald-500/50 border border-emerald-400" />
          <span>Active Geofence (Motorway Toll)</span>
        </div>
        <div className="flex items-center gap-2 text-rose-400">
          <span className="w-2.5 h-2.5 rounded-full bg-rose-500" />
          <span>Incident Location Pin</span>
        </div>
      </div>
    </div>
  )
}
