import { useEffect, useState, useRef, useCallback } from 'react'
import { useParams, Link, useSearchParams } from 'react-router-dom'
import { ArrowLeft, User, Bot, ExternalLink, RefreshCw } from 'lucide-react'
import { opsApi, ConvDetail, Message, TimelineEvent } from '../services/api'
import StatusBadge from '../components/StatusBadge'
import DemoPage from './DemoPage'
import Spinner from '../components/Spinner'

function MsgBubble({ msg }: { msg: Message }) {
  const isCustomer = msg.sender === 'customer'
  const isHuman = msg.sender === 'human_agent'
  const isSystem = msg.sender === 'system'

  if (isSystem) {
    return (
      <div className="flex justify-center my-1">
        <span className="text-xs text-gray-400 italic bg-gray-50 px-3 py-1 rounded-full">
          {msg.text}
        </span>
      </div>
    )
  }

  return (
    <div className={`flex ${isCustomer ? 'justify-start' : 'justify-end'}`}>
      <div className={`max-w-sm lg:max-w-lg xl:max-w-xl px-4 py-2.5 rounded-2xl text-sm leading-relaxed ${
        isCustomer
          ? 'bg-white border border-gray-200 text-gray-800 rounded-tl-sm'
          : isHuman
          ? 'bg-teal-50 border border-teal-100 text-slate-900 rounded-tr-sm'
          : 'bg-blue-50 border border-blue-100 text-slate-900 rounded-tr-sm'
      }`}>
        <p className="whitespace-pre-wrap">{msg.text}</p>
        <p className="text-xs mt-2 text-slate-600 capitalize">
          {msg.sender} · {new Date(msg.created_at).toLocaleTimeString('en-IN', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit' })}
        </p>
      </div>
    </div>
  )
}

export default function ConversationDetailPage() {
  const { id } = useParams<{ id: string }>()
  const [query] = useSearchParams()
  return query.get('demo') === '1' && id ? <DemoPage key={id} id={id}/> : <DeskThread key={id}/>
}

function DeskThread() {
  const { id } = useParams<{ id: string }>()
  const [conv, setConv] = useState<ConvDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [replyText, setReplyText] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')
  const bottomRef = useRef<HTMLDivElement>(null)
  const [timeline, setTimeline] = useState<TimelineEvent[]>([])

  const load = useCallback(() => {
    if (!id) return
    opsApi.getConversation(id)
      .then(c => { setConv(c); setLoading(false) })
      .catch(e => { setError(e.message); setLoading(false) })
  }, [id])

  useEffect(() => { load() }, [load])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [conv?.messages?.length])

  // Poll for updates every 5 seconds when human-owned
  useEffect(() => {
    if (!conv || conv.owner !== 'human') return
    const t = setInterval(load, 5000)
    return () => clearInterval(t)
  }, [conv?.owner, load])

  useEffect(() => {
    if (!id) return
    opsApi.timeline(id).then(setTimeline).catch(() => {})
  }, [id, conv?.messages?.length])

  async function handleTakeover() {
    if (!id) return
    await opsApi.takeover(id).catch(e => setError(e.message))
    load()
  }

  async function handleRelease() {
    if (!id) return
    await opsApi.release(id).catch(e => setError(e.message))
    load()
  }

  async function handleSend() {
    if (!id || !replyText.trim()) return
    setSending(true)
    try {
      await opsApi.sendMessage(id, replyText.trim())
      setReplyText('')
      load()
    } catch (e: any) {
      setError(e.message)
    } finally {
      setSending(false)
    }
  }

  if (loading) return <div className="flex justify-center items-center h-64"><Spinner size={8} /></div>
  if (!conv) return <div className="p-6 text-red-500">{error || 'Not found'}</div>

  const isHuman = conv.owner === 'human'
  const isTerminal = ['opted_out', 'closed'].includes(conv.state)

  return (
    <div className="thread flex h-full">
      {/* Chat panel */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top bar */}
        <div className="flex flex-wrap items-center gap-3 px-5 py-3 border-b border-gray-200 bg-white shrink-0">
          <Link aria-label="Back to conversations" to="/conversations" className="text-gray-400 hover:text-gray-600">
            <ArrowLeft size={16} />
          </Link>
          <div className="font-mono text-sm font-medium text-gray-800">{conv.awb}</div>
          <StatusBadge label={conv.state} />
          <span className="text-xs text-gray-400 uppercase">{conv.language}</span>

          <div className="ml-auto flex flex-wrap items-center gap-2">
            <Link to="?demo=1" className="text-sm font-semibold text-blue-800">Live demo</Link>
            <a
              href={conv.customer_link}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-1 text-xs text-gray-400 hover:text-red-500"
            >
              <ExternalLink size={12} /> Customer view
            </a>

            {!isTerminal && !isHuman && (
              <button
                onClick={handleTakeover}
                className="flex items-center gap-1.5 text-xs bg-red-500 text-white hover:bg-red-600 px-3 py-1.5 rounded-lg"
              >
                <User size={12} /> Take over
              </button>
            )}
            {isHuman && (
              <button
                onClick={handleRelease}
                className="flex items-center gap-1.5 text-xs bg-gray-100 text-gray-700 hover:bg-gray-200 px-3 py-1.5 rounded-lg"
              >
                <Bot size={12} /> Release to bot
              </button>
            )}
            <button aria-label="Refresh conversation" onClick={load} className="text-xs text-gray-400 hover:text-gray-600 px-2 py-1.5"><RefreshCw size={16}/></button>
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto px-5 py-4 space-y-3 bg-gray-50">
          {conv.messages.length === 0 ? (
            <p className="text-center text-gray-400 text-sm py-8">No messages yet</p>
          ) : (
            conv.messages.map(m => <MsgBubble key={m.id} msg={m} />)
          )}
          <div ref={bottomRef} />
        </div>

        {/* Reply box */}
        {isHuman && !isTerminal ? (
          <div className="px-5 py-3 border-t border-gray-200 bg-white shrink-0">
            <div className="flex gap-2">
              <input
                value={replyText}
                onChange={e => setReplyText(e.target.value)}
                onKeyDown={e => e.key === 'Enter' && !e.shiftKey && handleSend()}
                placeholder="Type a reply…"
                className="flex-1 border border-gray-200 rounded-xl px-4 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-300"
              />
              <button
                onClick={handleSend} disabled={sending || !replyText.trim()}
                className="bg-indigo-500 hover:bg-indigo-600 disabled:opacity-40 text-white px-5 py-2 rounded-xl text-sm font-medium"
              >
                {sending ? '…' : 'Send'}
              </button>
            </div>
            {error && <p className="text-red-500 text-xs mt-1">{error}</p>}
          </div>
        ) : !isHuman && !isTerminal ? (
          <div className="px-5 py-2.5 border-t border-gray-200 bg-white text-xs text-gray-400 text-center shrink-0">
            <Bot size={18} className="inline mr-2"/>Bot is managing this chat. Select “Take over” to reply.
          </div>
        ) : (
          <div className="px-5 py-2.5 border-t border-gray-200 bg-gray-50 text-xs text-gray-400 text-center shrink-0">
            Conversation ended
          </div>
        )}
      </div>

      {/* Sidebar */}
      <aside className="w-80 border-l border-gray-200 bg-white overflow-y-auto shrink-0">
        <div className="p-5 space-y-5">
          {/* Shipment */}
          <section>
            <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-3">Shipment</h3>
            {conv.shipment ? (
              <dl className="space-y-2 text-sm">
                <Row label="Brand" value={conv.shipment.brand} />
                <Row label="AWB" value={<span className="font-mono text-xs">{conv.shipment.awb}</span>} />
                <Row label="Status" value={<StatusBadge label={conv.shipment.status} />} />
                <Row label="Payment" value={
                  `${conv.shipment.payment_mode ?? '—'}${conv.shipment.cod_amount ? ` ₹${conv.shipment.cod_amount}` : ''}`
                } />
                {conv.shipment.address && (
                  <div>
                    <dt className="text-xs text-gray-400 mb-0.5">Address</dt>
                    <dd className="text-xs text-gray-700 leading-relaxed">
                      {conv.shipment.address.line1}<br />
                      {conv.shipment.address.city} {conv.shipment.address.pincode}
                    </dd>
                  </div>
                )}
                {conv.shipment.items && conv.shipment.items.length > 0 && (
                  <div>
                    <dt className="text-xs text-gray-400 mb-0.5">Items</dt>
                    <dd className="text-xs text-gray-700">
                      {conv.shipment.items.map(i => `${i.name} × ${i.qty}`).join(', ')}
                    </dd>
                  </div>
                )}
              </dl>
            ) : <p className="text-xs text-gray-400">No data</p>}
          </section>

          {/* NDR */}
          {conv.ndr && (
            <section>
              <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-3">Delivery attempt</h3>
              <dl className="space-y-2 text-sm">
                <Row label="ID" value={<span className="font-mono text-xs">{conv.ndr.ndr_id}</span>} />
                <Row label="Reason" value={conv.ndr.reason_code?.replace(/_/g,' ')} />
                <Row label="Attempt" value={`#${conv.ndr.attempt_no}`} />
                <Row label="Outreach" value={<StatusBadge label={conv.ndr.outreach_status} />} />
                {conv.ndr.courier_remark && (
                  <div>
                    <dt className="text-xs text-gray-400 mb-0.5">Courier note</dt>
                    <dd className="text-xs text-gray-600 italic">{conv.ndr.courier_remark}</dd>
                  </div>
                )}
              </dl>
            </section>
          )}

          {/* Proposal */}
          {conv.proposal && (
            <section>
              <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-3">Proposed action</h3>
              <dl className="space-y-2 text-sm">
                <Row label="Action" value={conv.proposal.action_type.replace(/_/g,' ')} />
                <Row label="Status" value={<StatusBadge label={conv.proposal.status} />} />
                <Row label="Rev" value={`#${conv.proposal.revision}`} />
                {conv.proposal.payload && Object.entries(conv.proposal.payload).map(([k, v]) => (
                  <Row key={k} label={k} value={String(v)} />
                ))}
              </dl>
            </section>
          )}
          {/* Timeline */}
          <section>
            <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wide mb-3">
              Timeline ({timeline.length})
            </h3>
            {timeline.length === 0 ? (
              <p className="text-xs text-gray-400">No events recorded yet.</p>
            ) : (
              <ol className="events">
                {timeline.map(e => (
                  <li key={e.id} className="text-xs">
                    <span className="text-gray-400 tabular-nums">
                      {new Date(e.occurred_at).toLocaleTimeString('en-IN', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit' })}
                    </span>{' '}
                    <span className="font-medium text-gray-700">
                      {e.event_type.replace(/_/g, ' ').toLowerCase()}
                    </span>{' '}
                    <span className="text-gray-400">· {e.actor}</span>
                    {e.details && Object.keys(e.details).length > 0 && (
                      <details className="mt-1 text-slate-600">
                        <summary className="cursor-pointer">Event details</summary>
                        {Object.entries(e.details).map(([k, v]) => (
                          <Row key={k} label={k.replace(/_/g, ' ')} value={String(v)} />
                        ))}
                      </details>
                    )}
                  </li>
                ))}
              </ol>
            )}
          </section>
        </div>
      </aside>
    </div>
  )
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-2">
      <dt className="text-xs text-gray-400 shrink-0">{label}</dt>
      <dd className="text-xs text-gray-700 text-right">{value ?? '—'}</dd>
    </div>
  )
}
