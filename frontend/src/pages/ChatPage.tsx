import { useState, useEffect, useRef } from 'react'
import { useParams } from 'react-router-dom'
import { Send } from 'lucide-react'

interface Msg { id: string; sender: string; text: string; created_at: string }

const QUICK_REPLIES = ['Yes', 'No', 'Tomorrow morning', 'Day after afternoon', 'STOP']

export default function ChatPage() {
  const { token } = useParams<{ token: string }>()
  const [messages, setMessages] = useState<Msg[]>([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [state, setState] = useState('')
  const [error, setError] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    fetch(`/api/chat/${token}`)
      .then(r => r.json())
      .then(d => { setState(d.state); setMessages(d.messages || []) })
      .catch(e => setError(e.message))
  }, [token])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages.length])

  async function send(textOverride?: string) {
    const text = (textOverride ?? input).trim()
    if (!text || sending) return
    setInput('')
    setSending(true)

    const tmpId = `tmp-${Date.now()}`
    setMessages(m => [...m, {
      id: tmpId, sender: 'customer', text,
      created_at: new Date().toISOString(),
    }])

    try {
      const resp = await fetch(`/api/chat/${token}/messages`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text }),
      })
      const data = await resp.json()
      const newMsgs: Msg[] = (data.new_replies || []).map((r: string, i: number) => ({
        id: `r-${Date.now()}-${i}`, sender: 'bot', text: r,
        created_at: new Date().toISOString(),
      }))
      if (newMsgs.length) {
        setMessages(m => [...m, ...newMsgs])
      }
    } catch (e: any) {
      setError(e.message)
    } finally {
      setSending(false)
    }
  }

  const isEnded = ['opted_out', 'closed', 'verified'].includes(state)

  return (
    <div className="min-h-screen bg-gradient-to-b from-gray-100 to-gray-200 flex items-start justify-center pt-4 pb-4 px-3">
      <div className="w-full max-w-sm bg-white rounded-3xl shadow-xl flex flex-col overflow-hidden"
        style={{ height: 'min(680px, 92vh)' }}>

        {/* Header */}
        <div className="bg-gradient-to-r from-red-500 to-red-600 px-5 py-4 shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 bg-white/20 rounded-full flex items-center justify-center text-sm">📦</div>
            <div>
              <p className="text-white font-semibold text-sm">Delivery Support</p>
              <p className="text-white/70 text-xs">
                {state === 'opted_out' ? 'Opted out' :
                 state === 'verified' ? 'Resolved ✓' :
                 state === 'handed_off' ? 'Connecting to agent…' :
                 'Here to help'}
              </p>
            </div>
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto px-4 py-4 space-y-3 bg-gray-50">
          {messages.length === 0 && (
            <div className="text-center py-8">
              <div className="text-3xl mb-2">👋</div>
              <p className="text-xs text-gray-400">Connecting you to delivery support…</p>
            </div>
          )}
          {messages.map(m => {
            const isCust = m.sender === 'customer'
            const isBot = m.sender === 'bot' || m.sender === 'human_agent'
            return (
              <div key={m.id} className={`flex ${isCust ? 'justify-end' : 'justify-start'}`}>
                <div className={`max-w-[82%] px-4 py-2.5 rounded-2xl text-sm leading-relaxed ${
                  isCust
                    ? 'bg-red-500 text-white rounded-br-sm'
                    : 'bg-white border border-gray-200 text-gray-800 rounded-bl-sm shadow-sm'
                }`}>
                  {m.text}
                </div>
              </div>
            )
          })}
          {sending && (
            <div className="flex justify-start">
              <div className="bg-white border border-gray-200 shadow-sm px-4 py-2.5 rounded-2xl rounded-bl-sm">
                <span className="flex gap-1">
                  <span className="w-1.5 h-1.5 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                  <span className="w-1.5 h-1.5 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                  <span className="w-1.5 h-1.5 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
                </span>
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Quick replies */}
        {!isEnded && (
          <div className="px-4 py-2 flex gap-2 overflow-x-auto shrink-0 bg-white border-t border-gray-100">
            {QUICK_REPLIES.map(r => (
              <button
                key={r}
                onClick={() => send(r)}
                className="text-xs border border-gray-200 rounded-full px-3 py-1.5 text-gray-600 hover:border-red-400 hover:text-red-500 whitespace-nowrap transition-colors shrink-0"
              >
                {r}
              </button>
            ))}
          </div>
        )}

        {/* Input */}
        {!isEnded ? (
          <div className="px-4 pb-4 pt-2 bg-white shrink-0">
            <div className="flex gap-2 items-end">
              <input
                value={input}
                onChange={e => setInput(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && !e.shiftKey && send()}
                placeholder="Type a message…"
                className="flex-1 border border-gray-200 rounded-2xl px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-red-300 resize-none"
                disabled={sending}
              />
              <button
                onClick={() => send()}
                disabled={sending || !input.trim()}
                className="bg-red-500 hover:bg-red-600 disabled:opacity-40 text-white p-2.5 rounded-2xl flex items-center justify-center transition-colors"
              >
                <Send size={16} />
              </button>
            </div>
            {error && <p className="text-red-500 text-xs mt-1.5">{error}</p>}
          </div>
        ) : (
          <div className="px-4 py-4 text-center text-xs text-gray-400 bg-white shrink-0 border-t border-gray-100">
            {state === 'opted_out'
              ? 'You have opted out. No further messages will be sent.'
              : state === 'verified'
              ? '✅ Your delivery has been updated. The courier will be with you soon.'
              : 'This conversation has ended.'}
          </div>
        )}
      </div>
    </div>
  )
}
