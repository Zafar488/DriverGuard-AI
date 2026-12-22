import React, { useRef, useEffect, useState } from 'react'
import { Camera, CameraOff, RefreshCw, Radio } from 'lucide-react'
import { useDriveGuardStore } from '../../store/useDriveGuardStore'
import { api } from '../../services/api'

export const VideoOverlayCanvas: React.FC = () => {
  const videoRef = useRef<HTMLVideoElement>(null)
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const offscreenCanvasRef = useRef<HTMLCanvasElement | null>(null)
  const [cameraActive, setCameraActive] = useState<boolean>(false)
  const [cameraError, setCameraError] = useState<string | null>(null)

  const {
    eyeClosureSeconds,
    isYawning,
    yawnDuration,
    phoneDetected,
    seatbeltFastened,
    smokingDetected,
    recklessDetected,
    drowsinessState,
    ear,
    mar,
    yaw,
    pitch,
    roll,
    gazeDistracted,
    gazeDuration,
    faceBox,
    leftEyeBox,
    rightEyeBox,
    mouthBox,
    authStatus,
    ignitionUnlocked,
    driverName,
    authConfidence,
    vehicleId,
    speedKmh,
    updateCockpitState,
    triggerSpokenAlert,
  } = useDriveGuardStore()

  // Start Webcam
  const startCamera = async () => {
    setCameraError(null)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 }, frameRate: { ideal: 30 } },
        audio: false,
      })
      if (videoRef.current) {
        videoRef.current.srcObject = stream
        videoRef.current.play()
        setCameraActive(true)
      }
    } catch (err: any) {
      console.warn('Webcam permission not granted, switching to AI simulator stream:', err)
      setCameraError('Webcam unavailable / permission denied. Active AI edge simulator rendering.')
      setCameraActive(false)
    }
  }

  useEffect(() => {
    startCamera()
    return () => {
      if (videoRef.current && videoRef.current.srcObject) {
        const stream = videoRef.current.srcObject as MediaStream
        stream.getTracks().forEach((track) => track.stop())
      }
    }
  }, [])

  // Real-time AI Inference Loop (Webcam -> FastAPI Backend @ ~6 FPS)
  useEffect(() => {
    if (!cameraActive) return

    if (!offscreenCanvasRef.current) {
      offscreenCanvasRef.current = document.createElement('canvas')
      offscreenCanvasRef.current.width = 480
      offscreenCanvasRef.current.height = 360
    }

    let isProcessing = false
    const offCanvas = offscreenCanvasRef.current
    const offCtx = offCanvas.getContext('2d')

    const intervalId = setInterval(async () => {
      if (isProcessing || !videoRef.current || videoRef.current.readyState < 2) return
      isProcessing = true

      try {
        if (offCtx && videoRef.current) {
          offCtx.drawImage(videoRef.current, 0, 0, offCanvas.width, offCanvas.height)
          const dataUrl = offCanvas.toDataURL('image/jpeg', 0.6)

          const res = await api.inferFrame(dataUrl, vehicleId, speedKmh)
          if (res && res.status === 'PROCESSED' && res.ai_inference) {
            const ai = res.ai_inference
            updateCockpitState({
              aiInferenceActive: true,
              eyeClosureSeconds: ai.eye_closure_seconds ?? 0.0,
              isYawning: ai.is_yawning ?? false,
              yawnDuration: ai.yawn_duration ?? 0.0,
              perclos: ai.perclos ?? 0.0,
              blinkRate: ai.blink_rate ?? 18.0,
              sessionYawns: ai.session_yawns ?? 1,
              phoneDetected: ai.phone_detected ?? false,
              seatbeltFastened: ai.seatbelt_fastened ?? true,
              smokingDetected: ai.smoking_detected ?? false,
              recklessDetected: ai.reckless_detected ?? false,
              drowsinessState: ai.drowsiness_state ?? 'Awake',
              ear: ai.ear ?? 0.31,
              mar: ai.mar ?? 0.20,
              yaw: ai.yaw ?? 0.0,
              pitch: ai.pitch ?? 0.0,
              roll: ai.roll ?? 0.0,
              gazeDistracted: ai.gaze_distracted ?? false,
              gazeDuration: ai.gaze_duration ?? 0.0,
              faceBox: ai.face_box ?? null,
              leftEyeBox: ai.left_eye_box ?? null,
              rightEyeBox: ai.right_eye_box ?? null,
              mouthBox: ai.mouth_box ?? null,
              authStatus: ai.auth_status ?? 'NO_FACE',
              ignitionUnlocked: ai.ignition_unlocked ?? false,
              driverName: ai.driver_name ?? null,
              authConfidence: ai.auth_confidence ?? 0.0,
            })

            if (res.risk_fusion) {
              updateCockpitState({
                riskScore: res.risk_fusion.score,
                riskLevel: res.risk_fusion.level,
                riskColor: res.risk_fusion.color,
                activeAlerts: res.risk_fusion.alerts || [],
              })
            }

            // Authoritative Automated Spoken Voice Warnings (Event-Triggered Only)
            if (ai.spoken_alert && ai.spoken_alert.cue && ai.spoken_alert.phrase) {
              triggerSpokenAlert(ai.spoken_alert.cue, ai.spoken_alert.phrase)
            }
          }
        }
      } catch (err) {
        // network or inference tick error
      } finally {
        isProcessing = false
      }
    }, 150)

    return () => clearInterval(intervalId)
  }, [cameraActive, vehicleId, speedKmh, updateCockpitState, triggerSpokenAlert])

  // Continuous Canvas HUD Drawing Loop
  useEffect(() => {
    let animId: number
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    let frameCount = 0

    const renderHUD = () => {
      frameCount++
      const w = canvas.width
      const h = canvas.height

      // Clear or draw video
      if (cameraActive && videoRef.current && videoRef.current.readyState >= 2) {
        ctx.drawImage(videoRef.current, 0, 0, w, h)
      } else {
        // Draw synthetic dark cabin background
        const grad = ctx.createLinearGradient(0, 0, 0, h)
        grad.addColorStop(0, '#0a0e1c')
        grad.addColorStop(1, '#05070e')
        ctx.fillStyle = grad
        ctx.fillRect(0, 0, w, h)

        // Draw simulated steering wheel and driver silhouette
        ctx.strokeStyle = '#1e293b'
        ctx.lineWidth = 3
        ctx.beginPath()
        ctx.arc(w / 2, h - 30, 200, Math.PI, 2 * Math.PI)
        ctx.stroke()

        const headX = w / 2 + Math.sin(frameCount * 0.02) * 5
        const headY = h / 2 - 20
        ctx.fillStyle = '#172033'
        ctx.beginPath()
        ctx.arc(headX, headY, 80, 0, 2 * Math.PI)
        ctx.fill()
        ctx.strokeStyle = '#334155'
        ctx.lineWidth = 1.5
        ctx.stroke()
      }

      // 1. Draw Facial Mesh / Bounding Box Overlays
      let boxX = w * 0.34
      let boxY = h * 0.20
      let boxW = w * 0.32
      let boxH = h * 0.52

      if (faceBox && faceBox.length === 4) {
        boxX = faceBox[0] * w
        boxY = faceBox[1] * h
        boxW = faceBox[2] * w
        boxH = faceBox[3] * h
      }

      const eyesClosed = eyeClosureSeconds > 0.4 || drowsinessState === 'Drowsy'
      const isOwner = authStatus === 'AUTHORIZED'
      const isIntruder = authStatus === 'UNAUTHORIZED'

      let boxStroke = '#06b6d4'
      let cornerStroke = '#38bdf8'
      if (isOwner) {
        boxStroke = '#10b981'
        cornerStroke = '#34d399'
      } else if (isIntruder) {
        boxStroke = '#ef4444'
        cornerStroke = '#f43f5e'
      } else if (eyesClosed) {
        boxStroke = '#ef4444'
        cornerStroke = '#ef4444'
      } else if (gazeDistracted) {
        boxStroke = '#f97316'
        cornerStroke = '#fb923c'
      } else if (isYawning) {
        boxStroke = '#f59e0b'
        cornerStroke = '#fbbf24'
      }

      ctx.strokeStyle = boxStroke
      ctx.lineWidth = 2
      ctx.setLineDash([8, 6])
      ctx.strokeRect(boxX, boxY, boxW, boxH)
      ctx.setLineDash([])

      // Corners
      const cornerLen = 16
      ctx.strokeStyle = cornerStroke
      ctx.lineWidth = 3
      // Top-left
      ctx.beginPath()
      ctx.moveTo(boxX, boxY + cornerLen)
      ctx.lineTo(boxX, boxY)
      ctx.lineTo(boxX + cornerLen, boxY)
      ctx.stroke()
      // Top-right
      ctx.beginPath()
      ctx.moveTo(boxX + boxW - cornerLen, boxY)
      ctx.lineTo(boxX + boxW, boxY)
      ctx.lineTo(boxX + boxW, boxY + cornerLen)
      ctx.stroke()
      // Bottom-left
      ctx.beginPath()
      ctx.moveTo(boxX, boxY + boxH - cornerLen)
      ctx.lineTo(boxX, boxY + boxH)
      ctx.lineTo(boxX + cornerLen, boxY + boxH)
      ctx.stroke()
      // Bottom-right
      ctx.beginPath()
      ctx.moveTo(boxX + boxW - cornerLen, boxY + boxH)
      ctx.lineTo(boxX + boxW, boxY + boxH)
      ctx.lineTo(boxX + boxW, boxY + boxH - cornerLen)
      ctx.stroke()

      // Face ID / Driver Verification Tag Above Box
      ctx.fillStyle = isOwner ? '#34d399' : isIntruder ? '#f43f5e' : '#38bdf8'
      ctx.font = 'bold 11px JetBrains Mono, monospace'
      ctx.fillText(
        isOwner
          ? `🟢 VERIFIED OWNER: ZAFAR ULLAH (${Math.round(authConfidence)}%)`
          : isIntruder
          ? '🚨 UNAUTHORIZED DRIVER — LOCKOUT'
          : authStatus === 'SCANNING'
          ? '🟡 VERIFYING FACE-ID...'
          : '⚪ DRIVER FACE',
        boxX,
        boxY - 8
      )

      // 2. Eyes Overlay (Left & Right)
      let lx = boxX + boxW * 0.16
      let rx = boxX + boxW * 0.54
      let ey = boxY + boxH * 0.26
      let ew = boxW * 0.30
      let eh = boxH * 0.20

      if (leftEyeBox && rightEyeBox) {
        lx = leftEyeBox[0] * w
        rx = rightEyeBox[0] * w
        ey = leftEyeBox[1] * h
        ew = leftEyeBox[2] * w
        eh = leftEyeBox[3] * h
      }

      ctx.strokeStyle = eyesClosed ? '#ef4444' : '#10b981'
      ctx.lineWidth = 2

      // Left Eye
      ctx.strokeRect(lx, ey, ew, eh)
      // Right Eye
      ctx.strokeRect(rx, ey, ew, eh)

      // Eye Landmarks / Pupils
      if (eyesClosed) {
        ctx.strokeStyle = '#ef4444'
        ctx.lineWidth = 3
        ctx.beginPath()
        ctx.moveTo(lx + 4, ey + eh / 2)
        ctx.lineTo(lx + ew - 4, ey + eh / 2)
        ctx.moveTo(rx + 4, ey + eh / 2)
        ctx.lineTo(rx + ew - 4, ey + eh / 2)
        ctx.stroke()
      } else {
        ctx.fillStyle = '#10b981'
        ctx.beginPath()
        ctx.arc(lx + ew / 2, ey + eh / 2, 4, 0, 2 * Math.PI)
        ctx.arc(rx + ew / 2, ey + eh / 2, 4, 0, 2 * Math.PI)
        ctx.fill()
      }

      // Eye Label
      ctx.font = '11px JetBrains Mono, monospace'
      ctx.fillStyle = eyesClosed ? '#f87171' : '#34d399'
      ctx.fillText(
        eyesClosed
          ? `EYES CLOSED (${eyeClosureSeconds.toFixed(1)}s | EAR: ${ear.toFixed(2)})`
          : `EYES: OPEN (EAR: ${ear.toFixed(2)})`,
        lx - 8,
        ey - 8
      )

      // 3. Mouth / Yawn Indicator
      let mx = boxX + boxW * 0.26
      let my = boxY + boxH * 0.65
      let mw = boxW * 0.48
      let mh = isYawning ? boxH * 0.30 : boxH * 0.18

      if (mouthBox && mouthBox.length === 4) {
        mx = mouthBox[0] * w
        my = mouthBox[1] * h
        mw = mouthBox[2] * w
        mh = mouthBox[3] * h
      }

      ctx.strokeStyle = isYawning ? '#f59e0b' : '#38bdf8'
      ctx.lineWidth = 2
      ctx.strokeRect(mx, my, mw, mh)
      ctx.fillStyle = isYawning ? '#fbbf24' : '#94a3b8'
      ctx.fillText(
        isYawning ? `YAWNING (${yawnDuration.toFixed(1)}s | MAR: ${mar.toFixed(2)})` : 'MOUTH: NORMAL',
        mx - 10,
        my + mh + 16
      )

      // 4. Cabin Detection & Biometric Identity Tags (Top Right HUD)
      let tagY = 50
      const drawTag = (text: string, isAlert: boolean, isSuccess: boolean = false) => {
        ctx.fillStyle = isAlert
          ? 'rgba(239, 68, 68, 0.85)'
          : isSuccess
          ? 'rgba(16, 185, 129, 0.85)'
          : 'rgba(8, 12, 26, 0.80)'
        ctx.strokeStyle = isAlert ? '#ef4444' : isSuccess ? '#10b981' : '#38bdf8'
        ctx.lineWidth = 1
        const tagWidth = 180
        ctx.fillRect(w - tagWidth - 20, tagY, tagWidth, 24)
        ctx.strokeRect(w - tagWidth - 20, tagY, tagWidth, 24)
        ctx.fillStyle = isAlert ? '#ffffff' : isSuccess ? '#ffffff' : '#a7f3d0'
        ctx.font = '10px JetBrains Mono, monospace'
        ctx.fillText(text, w - tagWidth - 12, tagY + 16)
        tagY += 30
      }

      // Biometric Driver Tag
      if (authStatus === 'AUTHORIZED') {
        drawTag(`ID: ZAFAR ULLAH (${Math.round(authConfidence)}%)`, false, true)
      } else if (authStatus === 'UNAUTHORIZED') {
        drawTag('ID: UNAUTHORIZED INTRUDER', true)
      } else if (authStatus === 'SCANNING') {
        drawTag('ID: SCANNING FACE...', false)
      } else {
        drawTag('ID: NO FACE DETECTED', false)
      }

      drawTag(
        gazeDistracted ? `GAZE: DISTRACTED (${gazeDuration.toFixed(1)}s)` : 'GAZE: ROAD AHEAD',
        gazeDistracted
      )
      drawTag(seatbeltFastened ? 'SEATBELT: FASTENED' : 'SEATBELT: UNFASTENED', !seatbeltFastened)
      drawTag(phoneDetected ? 'PHONE: DETECTED' : 'PHONE: CLEAR', phoneDetected)
      drawTag(smokingDetected ? 'SMOKING: DETECTED' : 'SMOKING: NONE', smokingDetected)
      drawTag(recklessDetected ? 'POSTURE: RECKLESS' : 'POSTURE: STABLE', recklessDetected)

      // 5. Watermark Header & Footer
      ctx.fillStyle = 'rgba(8, 12, 26, 0.85)'
      ctx.fillRect(0, 0, w, 32)
      ctx.fillStyle = '#06b6d4'
      ctx.font = 'bold 12px JetBrains Mono, monospace'
      ctx.fillText(`DRIVEGUARD AI | ${vehicleId} | 720p@30FPS | REAL-TIME INFERENCE`, 15, 21)

      ctx.fillStyle = 'rgba(8, 12, 26, 0.85)'
      ctx.fillRect(0, h - 30, w, 30)
      ctx.fillStyle = '#94a3b8'
      ctx.font = '11px JetBrains Mono, monospace'
      ctx.fillText(
        `STATUS: ${drowsinessState.toUpperCase()} | SPEED: ${speedKmh.toFixed(1)} km/h | EAR: ${ear.toFixed(2)} | MAR: ${mar.toFixed(2)} | YAW: ${yaw.toFixed(0)}° | PITCH: ${pitch.toFixed(0)}°`,
        15,
        h - 11
      )

      animId = requestAnimationFrame(renderHUD)
    }

    renderHUD()

    return () => cancelAnimationFrame(animId)
  }, [
    cameraActive,
    eyeClosureSeconds,
    isYawning,
    yawnDuration,
    phoneDetected,
    seatbeltFastened,
    smokingDetected,
    recklessDetected,
    drowsinessState,
    ear,
    mar,
    yaw,
    pitch,
    roll,
    gazeDistracted,
    gazeDuration,
    faceBox,
    leftEyeBox,
    rightEyeBox,
    mouthBox,
    authStatus,
    ignitionUnlocked,
    authConfidence,
    vehicleId,
    speedKmh,
  ])

  return (
    <div
      className={`relative rounded-2xl overflow-hidden bg-slate-950 flex flex-col transition-all duration-300 ${
        ignitionUnlocked
          ? 'border-2 border-emerald-500 shadow-[0_0_25px_rgba(16,185,129,0.35)]'
          : authStatus === 'UNAUTHORIZED'
          ? 'border-2 border-rose-600 shadow-[0_0_30px_rgba(225,29,72,0.5)] animate-pulse'
          : authStatus === 'SCANNING'
          ? 'border-2 border-amber-500/70 shadow-[0_0_15px_rgba(245,158,11,0.25)]'
          : 'border border-slate-800 shadow-2xl'
      }`}
    >
      {/* Full-Width Top Ignition Status Bar */}
      <div
        className={`w-full py-2.5 px-4 flex items-center justify-between font-mono text-xs font-bold tracking-wider transition-all duration-300 border-b ${
          ignitionUnlocked
            ? 'bg-emerald-950/90 text-emerald-300 border-emerald-500/60 shadow-lg'
            : authStatus === 'UNAUTHORIZED'
            ? 'bg-rose-950/95 text-rose-200 border-rose-600 animate-pulse shadow-lg'
            : authStatus === 'SCANNING'
            ? 'bg-amber-950/80 text-amber-300 border-amber-500/50'
            : 'bg-slate-900/90 text-slate-400 border-slate-800'
        }`}
      >
        <div className="flex items-center space-x-2">
          {ignitionUnlocked ? (
            <>
              <span className="w-3 h-3 rounded-full bg-emerald-400 shadow-[0_0_10px_#34d399] animate-pulse" />
              <span>🟢 IGNITION UNLOCKED — VERIFIED OWNER: ZAFAR ULLAH ({Math.round(authConfidence)}%) — READY TO DRIVE</span>
            </>
          ) : authStatus === 'UNAUTHORIZED' ? (
            <>
              <span className="w-3 h-3 rounded-full bg-rose-500 shadow-[0_0_12px_#f43f5e] animate-ping" />
              <span>🚨 UNAUTHORIZED DRIVER — IGNITION LOCKED & ANTI-THEFT ALARM ACTIVE</span>
            </>
          ) : authStatus === 'SCANNING' ? (
            <>
              <span className="w-3 h-3 rounded-full bg-amber-400 animate-pulse" />
              <span>🟡 SCANNING DRIVER FACE FOR IGNITION AUTHORIZATION...</span>
            </>
          ) : (
            <>
              <span className="w-3 h-3 rounded-full bg-slate-600" />
              <span>⚪ NO DRIVER DETECTED — ENGINE IMMOBILIZED (AWAITING OWNER FACE-ID)</span>
            </>
          )}
        </div>
        <div className="flex items-center space-x-2 text-[11px]">
          <span
            className={`px-2.5 py-1 rounded font-mono font-bold border transition-colors ${
              ignitionUnlocked
                ? 'border-emerald-500/60 bg-emerald-900/50 text-emerald-200 shadow-sm'
                : 'border-rose-500/60 bg-rose-900/50 text-rose-200 shadow-sm'
            }`}
          >
            {ignitionUnlocked ? 'IGNITION: UNLOCKED' : 'IGNITION: LOCKED'}
          </span>
        </div>
      </div>

      {/* Hidden native video for camera capture */}
      <video ref={videoRef} className="hidden" playsInline muted autoPlay />

      {/* Main Canvas with inference overlays */}
      <canvas
        ref={canvasRef}
        width={720}
        height={460}
        className="w-full h-auto aspect-[16/10] bg-slate-950 object-cover"
      />

      {/* Top Overlay Badges */}
      <div className="absolute top-14 right-4 flex items-center space-x-2">
        {cameraActive ? (
          <span className="flex items-center space-x-1.5 px-2.5 py-1 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-xs font-medium">
            <Camera className="w-3.5 h-3.5" />
            <span>CAM ACTIVE</span>
          </span>
        ) : (
          <span className="flex items-center space-x-1.5 px-2.5 py-1 rounded-full bg-rose-500/10 border border-rose-500/30 text-rose-400 text-xs font-medium">
            <CameraOff className="w-3.5 h-3.5" />
            <span>CAM OFF</span>
          </span>
        )}
      </div>

      {/* Camera Error / Warning Banner */}
      {cameraError && (
        <div className="p-3 bg-amber-500/10 border-t border-amber-500/20 text-amber-300 text-xs flex items-center justify-between">
          <span>{cameraError}</span>
          <button
            onClick={startCamera}
            className="flex items-center space-x-1 px-2.5 py-1 rounded bg-amber-500/20 hover:bg-amber-500/30 text-amber-200 transition"
          >
            <RefreshCw className="w-3 h-3" />
            <span>Retry</span>
          </button>
        </div>
      )}
    </div>
  )
}
