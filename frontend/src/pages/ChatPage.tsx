import { useState, useEffect, useRef } from 'react'
import { useParams } from 'react-router-dom'

interface Msg { id: string; sender: string; text: string; created_at: string }

export default function ChatPage() {
  const { token } = useParams<{ token: string }>()
  const [messages, setMessages] = useState<Msg[]>([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')
  const [state, setState] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    fetch(`/api/chat/${token}`)
      .then(r => r.json())
      .then(d => { setState(d.state); setMessages(d.messages || []) })
      .catch(e => setError(e.message))
  }, [token])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  async function send() {
    if (!input.trim() || sending) return
    const text = input.trim()
    setInput('')
    setSending(true)
    // Optimistically add customer message
    const tmpId = `tmp-${Date.now()}`
    setMessages(m => [...m, { id: tmpId, sender: 'customer', text, created_at: new Date().toISOString() }])
    try {
      const resp = await fetch(`/api/chat/${token}/messages`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text }),
      })
      const data = await resp.json()
      // Add new replies
      const newMsgs: Msg[] = (data.new_replies || []).map((r: string, i: number) => ({
        id: `reply-${Date.now()}-${i}`, sender: 'bot', text: r, created_at: new Date().toISOString()
      }))
      setMessages(m => [...m, ...newMsgs])
    } catch (e: any) {
      setError(e.message)
    } finally {
      setSending(false)
    }
  }

  const QUICK_REPLIES = ['Yes', 'No', 'Tomorrow morning', 'STOP']

  return (
    <div className="min-h-screen bg-gray-100 flex items-start justify-center pt-4 px-2">
      <div className="w-full max-w-sm bg-white rounded-2xl shadow-lg flex flex-col h-[90vh]">
        <div className="bg-red-500 text-white px-4 py-3 rounded-t-2xl">
          <h1 className="font-semibold text-sm">Delivery Support</h1>
          <p className="text-xs opacity-80">{state || 'connecting…'}</p>
        </div>

        <div className="flex-1 overflow-y-auto px-3 py-3 space-y-2">
          {messages.length === 0 && (
            <p className="text-xs text-center text-gray-400 py-4">Connecting to support…</p>
          )}
          {messages.map(m => (
            <div key={m.id} className={`flex ${m.sender === 'customer' ? 'justify-end' : 'justify-start'}`}>
              <div className={`max-w-[80%] px-3 py-2 rounded-xl text-sm ${
                m.sender === 'customer' ? 'bg-red-500 text-white rounded-br-sm'
                : 'bg-gray-100 text-gray-800 rounded-bl-sm'
              }`}>
                {m.text}
              </div>
            </div>
          ))}
          {sending && (
            <div className="flex justify-start">
              <div className="bg-gray-100 text-gray-400 px-3 py-2 rounded-xl text-sm rounded-bl-sm">…</div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Quick replies */}
        <div className="px-3 py-2 flex gap-2 overflow-x-auto">
          {QUICK_REPLIES.map(r => (
            <button key={r} onClick={() => { setInput(r); }}
              className="text-xs border border-gray-300 rounded-full px-3 py-1 text-gray-600 hover:border-red-400 hover:text-red-500 whitespace-nowrap">
              {r}
            </button>
          ))}
        </div>

        <div className="px-3 pb-3 flex gap-2">
          <input
            value={input} onChange={e => setInput(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && send()}
            placeholder="Type a message…"
            className="flex-1 border border-gray-200 rounded-full px-4 py-2 text-sm focus:outline-none focus:border-red-400"
          />
          <button onClick={send} disabled={sending}
            className="bg-red-500 text-white rounded-full px-4 py-2 text-sm disabled:opacity-50">
            Send
          </button>
        </div>
        {error && <p className="text-red-500 text-xs text-center pb-2">{error}</p>}
      </div>
    </div>
  )
}
