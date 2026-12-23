import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { opsApi, ConvDetail, Message } from '../services/api'

export default function ConversationDetailPage() {
  const { id } = useParams<{ id: string }>()
  const [conv, setConv] = useState<ConvDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [replyText, setReplyText] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')

  function reload() {
    if (!id) return
    opsApi.getConversation(id).then(setConv).catch(e => setError(e.message)).finally(() => setLoading(false))
  }

  useEffect(() => { reload() }, [id])

  async function handleTakeover() {
    if (!id) return
    await opsApi.takeover(id)
    reload()
  }

  async function handleRelease() {
    if (!id) return
    await opsApi.release(id)
    reload()
  }

  async function handleSend() {
    if (!id || !replyText.trim()) return
    setSending(true)
    try {
      await opsApi.sendMessage(id, replyText.trim())
      setReplyText('')
      reload()
    } catch (e: any) {
      setError(e.message)
    } finally {
      setSending(false)
    }
  }

  if (loading) return <div className="p-6 text-gray-400">Loading…</div>
  if (!conv) return <div className="p-6 text-red-500">{error || 'Not found'}</div>

  const isHuman = conv.owner === 'human'

  return (
    <div className="flex h-full">
      {/* Chat panel */}
      <div className="flex-1 flex flex-col p-4">
        <div className="flex items-center gap-3 mb-4">
          <h2 className="font-mono text-sm text-gray-700 font-semibold">{conv.awb}</h2>
          <span className="text-xs bg-gray-100 text-gray-600 px-2 py-0.5 rounded-full">{conv.state}</span>
          <span className="text-xs text-gray-400">{conv.language}</span>
          <div className="ml-auto flex gap-2">
            {!isHuman && (
              <button onClick={handleTakeover} className="text-xs bg-indigo-100 text-indigo-700 px-3 py-1 rounded hover:bg-indigo-200">
                Take over
              </button>
            )}
            {isHuman && (
              <button onClick={handleRelease} className="text-xs bg-gray-100 text-gray-700 px-3 py-1 rounded hover:bg-gray-200">
                Release to bot
              </button>
            )}
          </div>
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto space-y-2 mb-4">
          {conv.messages.map(m => (
            <div key={m.id} className={`flex ${m.sender === 'customer' ? 'justify-start' : 'justify-end'}`}>
              <div className={`max-w-xs lg:max-w-md px-3 py-2 rounded-lg text-sm ${
                m.sender === 'customer'
                  ? 'bg-white border border-gray-200 text-gray-800'
                  : m.sender === 'human_agent'
                  ? 'bg-indigo-500 text-white'
                  : 'bg-red-500 text-white'
              }`}>
                <p>{m.text}</p>
                <p className="text-xs opacity-60 mt-0.5">{m.sender} · {new Date(m.created_at).toLocaleTimeString()}</p>
              </div>
            </div>
          ))}
        </div>

        {/* Reply box — only when human-owned */}
        {isHuman && (
          <div className="flex gap-2">
            <input
              value={replyText} onChange={e => setReplyText(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && !e.shiftKey && handleSend()}
              placeholder="Type a message…"
              className="flex-1 border border-gray-300 rounded px-3 py-2 text-sm"
            />
            <button onClick={handleSend} disabled={sending}
              className="bg-red-500 text-white px-4 py-2 rounded text-sm disabled:opacity-50">
              Send
            </button>
          </div>
        )}
        {error && <p className="text-red-500 text-xs mt-1">{error}</p>}
      </div>

      {/* Sidebar */}
      <aside className="w-72 border-l border-gray-200 p-4 bg-white overflow-y-auto">
        <h3 className="font-semibold text-gray-700 mb-3 text-sm">Shipment</h3>
        {conv.shipment ? (
          <dl className="text-xs space-y-1 text-gray-600">
            <div><dt className="text-gray-400 inline">Brand </dt><dd className="inline font-medium">{conv.shipment.brand}</dd></div>
            <div><dt className="text-gray-400 inline">Status </dt><dd className="inline">{conv.shipment.status}</dd></div>
            <div><dt className="text-gray-400 inline">Payment </dt><dd className="inline">{conv.shipment.payment_mode} {conv.shipment.cod_amount ? `₹${conv.shipment.cod_amount}` : ''}</dd></div>
            {conv.shipment.address && (
              <div><dt className="text-gray-400 block">Address</dt>
                <dd>{conv.shipment.address.line1}, {conv.shipment.address.city} {conv.shipment.address.pincode}</dd>
              </div>
            )}
          </dl>
        ) : <p className="text-xs text-gray-400">No shipment data</p>}

        {conv.ndr && (
          <>
            <h3 className="font-semibold text-gray-700 mt-4 mb-3 text-sm">NDR</h3>
            <dl className="text-xs space-y-1 text-gray-600">
              <div><dt className="text-gray-400 inline">ID </dt><dd className="inline font-mono">{conv.ndr.ndr_id}</dd></div>
              <div><dt className="text-gray-400 inline">Reason </dt><dd className="inline">{conv.ndr.reason_code}</dd></div>
              <div><dt className="text-gray-400 inline">Attempt </dt><dd className="inline">#{conv.ndr.attempt_no}</dd></div>
              <div><dt className="text-gray-400 inline">Status </dt><dd className="inline">{conv.ndr.outreach_status}</dd></div>
            </dl>
          </>
        )}
      </aside>
    </div>
  )
}
