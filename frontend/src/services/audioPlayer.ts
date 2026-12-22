/**
 * DriveGuard-AI Enterprise Edge Audio Engine
 * High-fidelity automotive spoken alert sound system:
 * - Plays pre-cached studio WAV audio files with zero network latency
 * - Synthesizes a dual-tone alert chime (880Hz -> 1760Hz)
 * - Supports Dual (EN+UR), English Only, and Urdu Only language modes
 * - Strict 5.0-second per-category cooldown to prevent audio clipping or stutter
 * - Graceful fallback to browser Web Speech API
 */

export type AudioLanguageMode = 'dual' | 'en' | 'ur'

class DriveGuardAudioEngine {
  private audioCache: Map<string, HTMLAudioElement> = new Map()
  private audioCtx: AudioContext | null = null
  private cooldowns: Map<string, number> = new Map()
  private isMuted: boolean = false
  private languageMode: AudioLanguageMode = 'dual'
  private isUnlocked: boolean = false
  private isPlaying: boolean = false

  constructor() {
    this.preloadClips()
  }

  public setLanguageMode(mode: AudioLanguageMode) {
    this.languageMode = mode
  }

  public getLanguageMode(): AudioLanguageMode {
    return this.languageMode
  }

  public setMuted(muted: boolean) {
    this.isMuted = muted
    if (muted && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel()
    }
  }

  public getMuted(): boolean {
    return this.isMuted
  }

  public unlockAudioContext() {
    if (this.isUnlocked) return
    try {
      if (!this.audioCtx) {
        const AudioContextClass = window.AudioContext || (window as any).webkitAudioContext
        if (AudioContextClass) {
          this.audioCtx = new AudioContextClass()
        }
      }
      if (this.audioCtx && this.audioCtx.state === 'suspended') {
        this.audioCtx.resume()
      }
      this.isUnlocked = true
    } catch (e) {
      console.warn('AudioContext unlock failed:', e)
    }
  }

  private preloadClips() {
    const cues = ['alert_drowsy', 'alert_gaze', 'alert_seatbelt', 'alert_phone', 'alert_reckless']
    const variants = ['', '_en', '_ur']

    cues.forEach((cue) => {
      variants.forEach((v) => {
        const key = `${cue}${v}`
        const url = `/assets/audio/${key}.wav`
        const audio = new Audio(url)
        audio.preload = 'auto'
        this.audioCache.set(key, audio)
      })
    })
  }

  /**
   * Plays a high-visibility 100ms attention chime before spoken warning
   */
  public playChime(): Promise<void> {
    return new Promise((resolve) => {
      this.unlockAudioContext()
      if (!this.audioCtx) {
        resolve()
        return
      }

      try {
        const now = this.audioCtx.currentTime
        const osc = this.audioCtx.createOscillator()
        const gain = this.audioCtx.createGain()

        osc.type = 'sine'
        // Tone jump: 880Hz (A5) to 1320Hz (E6)
        osc.frequency.setValueAtTime(880, now)
        osc.frequency.exponentialRampToValueAtTime(1320, now + 0.1)

        gain.gain.setValueAtTime(0.18, now)
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.18)

        osc.connect(gain)
        gain.connect(this.audioCtx.destination)

        osc.start(now)
        osc.stop(now + 0.2)
        osc.onended = () => resolve()
      } catch (e) {
        resolve()
      }
    })
  }

  /**
   * Plays the designated alert audio with event-latching and anti-noise locks.
   * Only triggers when a genuine violation occurs; prevents overlapping speech.
   */
  public async playAlert(cueKey: string, fallbackUrduText?: string): Promise<boolean> {
    if (this.isMuted || this.isPlaying) return false

    const now = Date.now()
    const lastPlayed = this.cooldowns.get(cueKey) || 0
    // Enforce 8.0s per-category cooldown to prevent repetitive voice looping
    if (now - lastPlayed < 8000) {
      return false
    }
    this.cooldowns.set(cueKey, now)
    this.isPlaying = true

    this.unlockAudioContext()

    // Determine target WAV file based on language mode
    let targetKey = cueKey
    if (this.languageMode === 'en') {
      targetKey = `${cueKey}_en`
    } else if (this.languageMode === 'ur') {
      targetKey = `${cueKey}_ur`
    }

    const cachedAudio = this.audioCache.get(targetKey) || this.audioCache.get(cueKey)

    if (cachedAudio) {
      try {
        cachedAudio.currentTime = 0
        cachedAudio.volume = 1.0

        await new Promise<void>((resolve) => {
          let resolved = false
          const finish = () => {
            if (!resolved) {
              resolved = true
              this.isPlaying = false
              resolve()
            }
          }
          cachedAudio.onended = finish
          cachedAudio.onerror = finish
          const playPromise = cachedAudio.play()
          if (playPromise !== undefined) {
            playPromise.catch(() => finish())
          } else {
            finish()
          }
        })
        return true
      } catch (err) {
        console.warn(`HTML5 audio playback error for ${targetKey}, falling back to TTS:`, err)
        this.isPlaying = false
      }
    }

    // Fallback to browser SpeechSynthesis with dual / Roman Urdu utterance
    if ('speechSynthesis' in window) {
      try {
        this.isPlaying = true
        window.speechSynthesis.cancel()
        const phrase = fallbackUrduText || this.getEnglishPhraseForCue(cueKey)
        const utterance = new SpeechSynthesisUtterance(phrase)
        utterance.lang = 'en-US'
        utterance.rate = 1.0
        utterance.pitch = 1.0
        utterance.onend = () => {
          this.isPlaying = false
        }
        utterance.onerror = () => {
          this.isPlaying = false
        }
        window.speechSynthesis.speak(utterance)
        return true
      } catch (e) {
        console.warn('SpeechSynthesis fallback failed:', e)
        this.isPlaying = false
      }
    }

    this.isPlaying = false
    return false
  }

  private getEnglishPhraseForCue(cue: string): string {
    switch (cue) {
      case 'alert_drowsy':
        return 'Wake up, open your eyes! Aap gaari chala rahay hain!'
      case 'alert_yawn':
        return 'Wake up, drowsiness detected! Jaag jao, aap ko neend aa rahi hai!'
      case 'alert_gaze':
        return 'Please look straight and focus on the road! Seedha dekhein!'
      case 'alert_seatbelt':
        return 'Please fasten your seatbelt. Seatbelt bandhein!'
      case 'alert_phone':
        return 'Do not use your mobile phone while driving! Mobile phone use na karein!'
      case 'alert_reckless':
        return 'Warning! Reckless driving detected.'
      default:
        return 'Warning! Attention required.'
    }
  }
}

export const audioEngine = new DriveGuardAudioEngine()
