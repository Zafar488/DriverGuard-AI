import React, { useState, useEffect } from 'react'
import { Bot, Send, BrainCircuit, X, MessageSquare, Volume2, Sparkles, CheckCircle2, HelpCircle } from 'lucide-react'
import { api } from '../../services/api'
import { useDriveGuardStore } from '../../store/useDriveGuardStore'

interface CopilotWidgetProps {
  isOpen: boolean
  onClose: () => void
}

export const CopilotWidget: React.FC<CopilotWidgetProps> = ({ isOpen, onClose }) => {
  const { copilotMessages, addCopilotMessage, vehicleId, riskScore, speedKmh } = useDriveGuardStore()
  const [inputText, setInputText] = useState('')
  const [loading, setLoading] = useState(false)
  const [activeQuiz, setActiveQuiz] = useState<any | null>(null)
  const [quizFeedback, setQuizFeedback] = useState<any | null>(null)

  const handleSendMessage = async (textToSend?: string) => {
    const text = textToSend || inputText
    if (!text.trim() || loading) return

    addCopilotMessage('driver', text)
    if (!textToSend) setInputText('')
    setLoading(true)

    try {
      const res = await api.copilotChat({
        message: text,
        session_id: vehicleId,
        context: { risk_score: riskScore, speed_kmh: speedKmh },
      })

      if (typeof res.reply !== 'string') throw new Error('Copilot returned no reply')
      addCopilotMessage('copilot', res.reply)

      // Speak response
      if ('speechSynthesis' in window) {
        window.speechSynthesis.cancel()
        const utt = new SpeechSynthesisUtterance(res.reply)
        utt.rate = 1.05
        window.speechSynthesis.speak(utt)
      }
    } catch (e: any) {
      addCopilotMessage('system', 'Copilot offline or unreachable.')
    } finally {
      setLoading(false)
    }
  }

  const handleFetchAwakeningQuiz = async () => {
    setQuizFeedback(null)
    try {
      const quiz = await api.getCopilotQuiz()
      setActiveQuiz(quiz)
      if ('speechSynthesis' in window) {
        window.speechSynthesis.cancel()
        const utt = new SpeechSynthesisUtterance(quiz.spoken_prompt)
        window.speechSynthesis.speak(utt)
      }
    } catch (e) {
      console.error(e)
    }
  }

  const handleAnswerQuiz = async (answer: string) => {
    if (!activeQuiz) return
    try {
      const res = await api.verifyQuizAnswer(activeQuiz.quiz_id, answer)
      setQuizFeedback(res)
      if ('speechSynthesis' in window) {
        window.speechSynthesis.cancel()
        const utt = new SpeechSynthesisUtterance(res.spoken_response)
        window.speechSynthesis.speak(utt)
      }
    } catch (e) {
      console.error(e)
    }
  }

  if (!isOpen) return null

  return (
    <div className="fixed inset-y-0 right-0 w-96 bg-[#090d1f] border-l border-slate-800 z-50 flex flex-col shadow-2xl backdrop-blur">
      {/* Header */}
      <div className="p-4 border-b border-slate-800 flex items-center justify-between bg-slate-900/60">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-indigo-600/30 text-indigo-400 flex items-center justify-center border border-indigo-500/30">
            <Bot className="w-4 h-4" />
          </div>
          <div>
            <h3 className="text-sm font-bold font-mono text-slate-100 flex items-center gap-1.5">
              <span>AI VOICE COPILOT</span>
              <Sparkles className="w-3.5 h-3.5 text-indigo-400" />
            </h3>
            <span className="text-[10px] font-mono text-slate-400">Gemini 2.5 Flash & In-Cabin Brain</span>
          </div>
        </div>
        <button
          onClick={onClose}
          className="p-1 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-slate-800 transition-colors"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      {/* Awakening Challenge Banner */}
      <div className="p-3 bg-indigo-950/40 border-b border-indigo-900/50 flex items-center justify-between">
        <div className="flex items-center gap-2 text-indigo-300 text-xs font-mono">
          <BrainCircuit className="w-4 h-4 text-indigo-400" />
          <span>Cognitive Alertness Challenge</span>
        </div>
        <button
          onClick={handleFetchAwakeningQuiz}
          className="px-2 py-1 rounded bg-indigo-600 hover:bg-indigo-500 text-white font-mono text-[10px] font-bold transition-all"
        >
          START QUIZ
        </button>
      </div>

      {/* Interactive Quiz Card if active */}
      {activeQuiz && (
        <div className="p-4 m-3 rounded-xl bg-slate-900 border border-indigo-500/40 space-y-3">
          <div className="flex items-center justify-between text-xs font-mono text-indigo-300">
            <span className="font-bold">PROACTIVE AWAKENING QUIZ</span>
            <button onClick={() => setActiveQuiz(null)} className="text-slate-500 hover:text-slate-300">
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
          <p className="text-xs font-mono text-slate-200">{activeQuiz.question}</p>
          <div className="grid grid-cols-2 gap-2">
            {activeQuiz.options.map((opt: string, idx: number) => (
              <button
                key={idx}
                onClick={() => handleAnswerQuiz(opt)}
                className="p-2 rounded-lg bg-slate-950 border border-slate-800 hover:border-indigo-500 text-xs font-mono text-slate-300 text-left transition-all"
              >
                {opt}
              </button>
            ))}
          </div>

          {quizFeedback && (
            <div
              className={`p-2.5 rounded-lg border text-xs font-mono ${
                quizFeedback.is_correct
                  ? 'bg-emerald-950/80 border-emerald-700 text-emerald-300'
                  : 'bg-rose-950/80 border-rose-700 text-rose-300'
              }`}
            >
              {quizFeedback.feedback}
            </div>
          )}
        </div>
      )}

      {/* Chat Messages */}
      <div className="flex-1 overflow-y-auto p-4 space-y-3">
        {copilotMessages.map((m, idx) => (
          <div
            key={idx}
            className={`flex flex-col ${m.sender === 'driver' ? 'items-end' : 'items-start'}`}
          >
            <div
              className={`max-w-[85%] rounded-2xl px-3.5 py-2.5 text-xs font-mono leading-relaxed ${
                m.sender === 'driver'
                  ? 'bg-cyan-600 text-white rounded-br-none'
                  : m.sender === 'system'
                  ? 'bg-slate-800 text-slate-300'
                  : 'bg-slate-900 border border-slate-800 text-slate-200 rounded-bl-none'
              }`}
            >
              {m.text}
            </div>
            <span className="text-[9px] font-mono text-slate-500 mt-1 px-1">{m.time}</span>
          </div>
        ))}

        {loading && (
          <div className="flex items-center gap-2 text-xs font-mono text-slate-400">
            <span className="w-2 h-2 rounded-full bg-indigo-400 animate-ping" />
            <span>Copilot thinking...</span>
          </div>
        )}
      </div>

      {/* Quick Prompts */}
      <div className="px-3 py-2 border-t border-slate-800/80 flex gap-1.5 overflow-x-auto">
        <button
          onClick={() => handleSendMessage('Mera safety score kya hai?')}
          className="px-2.5 py-1 rounded-full bg-slate-900 hover:bg-slate-800 border border-slate-800 text-[10px] font-mono text-slate-400 hover:text-slate-200 whitespace-nowrap transition-colors"
        >
          Score Check?
        </button>
        <button
          onClick={() => handleSendMessage('Nearest rest stop kahan hai?')}
          className="px-2.5 py-1 rounded-full bg-slate-900 hover:bg-slate-800 border border-slate-800 text-[10px] font-mono text-slate-400 hover:text-slate-200 whitespace-nowrap transition-colors"
        >
          Nearest Rest Stop?
        </button>
        <button
          onClick={() => handleSendMessage('Mujhe neend aa rahi hai.')}
          className="px-2.5 py-1 rounded-full bg-slate-900 hover:bg-slate-800 border border-slate-800 text-[10px] font-mono text-slate-400 hover:text-slate-200 whitespace-nowrap transition-colors"
        >
          Feeling Sleepy
        </button>
      </div>

      {/* Input Form */}
      <div className="p-3 border-t border-slate-800 bg-slate-950 flex items-center gap-2">
        <input
          type="text"
          placeholder="Ask Copilot by voice or text..."
          value={inputText}
          onChange={(e) => setInputText(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && handleSendMessage()}
          className="flex-1 bg-slate-900 border border-slate-800 rounded-xl px-3 py-2 text-xs font-mono text-slate-200 placeholder:text-slate-500 focus:outline-none focus:border-cyan-500"
        />
        <button
          onClick={() => handleSendMessage()}
          disabled={loading || !inputText.trim()}
          className="p-2 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white transition-all disabled:opacity-50"
        >
          <Send className="w-4 h-4" />
        </button>
      </div>
    </div>
  )
}
