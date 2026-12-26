import { useState, useEffect, useRef } from 'react'
import { useParams } from 'react-router-dom'
import type { ConvDetail } from '../services/api'
import { Send, Truck } from 'lucide-react'

interface Msg { id: string; sender: string; text: string; created_at: string }

const QUICK_REPLIES = ['Yes', 'No', 'Tomorrow morning', 'Day after afternoon', 'STOP']

export default function ChatPage({ demo }: { demo?: { conv: ConvDetail; token: string; refresh: () => Promise<void>; stale: boolean } }) {
  const params = useParams<{ token: string }>()
  const token = demo?.token ?? params.token
  const [pending, setPending] = useState<Msg | null>(null)
  const [localMessages, setMessages] = useState<Msg[]>([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [localState, setState] = useState('')
  const [error, setError] = useState('')
  const state = demo?.conv.state ?? localState
  const messages = demo ? demo.conv.messages : localMessages
  const quickReplies = !demo ? QUICK_REPLIES
    : state === 'awaiting_confirmation' ? ['Yes', 'No', 'STOP']
    : demo.conv.ndr?.reason_code === 'COD_NOT_READY' ? ['Pay online', 'Deliver later', 'STOP']
    : demo.conv.ndr?.reason_code === 'ADDRESS_ISSUE' ? ['Update address', 'STOP']
    : demo.conv.ndr?.reason_code === 'CUSTOMER_REFUSED' ? ['Keep order', 'Return order', 'STOP']
    : ['Tomorrow morning', 'Tomorrow evening', 'STOP']
  const embedded = !!demo
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (embedded) return
    fetch(`/api/chat/${token}`)
      .then(r => r.json())
      .then(d => { setState(d.state); setMessages(d.messages || []) })
      .catch(e => setError(e.message))
  }, [token, embedded])

  useEffect(() => {
    const panel = bottomRef.current?.parentElement
    if (panel) panel.scrollTop = panel.scrollHeight
  }, [messages.length, pending])

  async function send(textOverride?: string) {
    const text = (textOverride ?? input).trim()
    if (!text || sending) return
    setInput('')
    setSending(true)

    const tmpId = `tmp-${Date.now()}`
    const outgoing = {
      id: tmpId, sender: 'customer', text,
      created_at: new Date().toISOString(),
    }
    if (demo) {
      setPending(outgoing)
      setError('')
    } else setMessages(m => [...m, outgoing])

    try {
      const resp = await fetch(`/api/chat/${token}/messages`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text }),
      })
      if (demo) {
        if (!resp.ok) setError('Message could not be verified. Check the timeline before retrying.')
        return
      }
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
      if (demo) {
        await demo.refresh()
        setPending(null)
      }
      setSending(false)
    }
  }

  const isEnded = ['opted_out', 'closed', 'verified'].includes(state)

  return (
    <div className="customer h-dvh flex items-center justify-center bg-slate-100">
      <div className="w-full max-w-md bg-white sm:rounded-3xl shadow-xl h-full sm:h-[min(800px,94dvh)] flex flex-col overflow-hidden"
        >

        {/* Header */}
        <div className="bg-teal-900 px-5 py-4 shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-white/20 rounded-full flex items-center justify-center text-sm"><Truck className="text-white" size={21}/></div>
            <div>
              <p className="text-white font-semibold text-sm">Delivery Support</p>
              <p className="text-teal-50 text-xs">
                {state === 'opted_out' ? 'Opted out' :
                 state === 'verified' ? 'Resolved ✓' :
                 state === 'handed_off' ? 'Connecting to agent…' :
                 'Here to help'}
              </p>
            </div>
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto px-4 py-4 space-y-3 chat-paper">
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
                    ? 'bg-[#dcf8ce] shadow-sm text-slate-900 rounded-br-sm'
                    : 'bg-white border border-gray-200 text-gray-800 rounded-bl-sm shadow-sm'
                }`}>
                  {m.text}
                  <time className="block text-right text-[11px] text-slate-600 mt-1">{new Date(m.created_at).toLocaleTimeString('en-IN',{hour:'2-digit',minute:'2-digit'})}</time>
                </div>
              </div>
            )
          })}
          {pending && messages[messages.length - 1]?.text !== pending.text && (
            <p className="ml-auto w-fit bg-[#dcf8ce] rounded-xl p-3 text-sm">{pending.text}</p>
          )}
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
          <div className="px-4 py-2 flex gap-2 flex-wrap shrink-0 bg-white border-t border-gray-100">
            {quickReplies.map(r => (
              <button
                key={r} disabled={!!demo && (sending || demo.stale)}
                onClick={() => send(r)}
                className="text-sm border border-teal-200 rounded-full px-3 py-2 text-teal-800 hover:bg-teal-50 whitespace-nowrap transition-colors shrink-0"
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
                className="flex-1 border border-gray-200 rounded-2xl px-4 py-2.5 min-w-0 text-base focus:outline-none focus:ring-2 focus:ring-teal-300 resize-none"
                disabled={sending || demo?.stale}
              />
              <button
                aria-label="Send message" onClick={() => send()}
                disabled={sending || demo?.stale || !input.trim()}
                className="bg-teal-800 hover:bg-teal-900 disabled:opacity-40 text-white p-2.5 rounded-2xl flex items-center justify-center transition-colors"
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
              ? 'Your delivery details have been updated.'
              : 'This conversation has ended.'}
          </div>
        )}
      </div>
    </div>
  )
}
