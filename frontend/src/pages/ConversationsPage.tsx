import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { opsApi, ConvSummary } from '../services/api'

const STATE_COLORS: Record<string, string> = {
  contacted: 'bg-blue-100 text-blue-700',
  collecting: 'bg-yellow-100 text-yellow-700',
  awaiting_confirmation: 'bg-orange-100 text-orange-700',
  applying: 'bg-purple-100 text-purple-700',
  verified: 'bg-green-100 text-green-700',
  opted_out: 'bg-gray-100 text-gray-500',
  closed: 'bg-gray-100 text-gray-500',
  handed_off: 'bg-red-100 text-red-700',
  human_owned: 'bg-indigo-100 text-indigo-700',
}

export default function ConversationsPage() {
  const [convs, setConvs] = useState<ConvSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')

  useEffect(() => {
    setLoading(true)
    const q = search ? `?awb=${encodeURIComponent(search)}` : ''
    opsApi.listConversations(q)
      .then(setConvs)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
  }, [search])

  return (
    <div className="p-6">
      <h1 className="text-xl font-semibold text-gray-800 mb-4">Conversations</h1>
      <input
        value={search} onChange={e => setSearch(e.target.value)}
        placeholder="Search by AWB…"
        className="border border-gray-300 rounded px-3 py-2 text-sm w-64 mb-4"
      />
      {error && <p className="text-red-500 text-sm mb-2">{error}</p>}
      {loading ? (
        <p className="text-gray-400 text-sm">Loading…</p>
      ) : convs.length === 0 ? (
        <p className="text-gray-400 text-sm">No conversations yet. Import NDRs to start.</p>
      ) : (
        <div className="space-y-2">
          {convs.map(c => (
            <Link key={c.id} to={`/conversations/${c.id}`}
              className="flex items-center justify-between bg-white rounded border border-gray-200 px-4 py-3 hover:border-red-300 transition">
              <div>
                <span className="font-mono text-sm text-gray-700">{c.awb}</span>
                <span className={`ml-3 text-xs px-2 py-0.5 rounded-full font-medium ${STATE_COLORS[c.state] || 'bg-gray-100 text-gray-600'}`}>
                  {c.state}
                </span>
                <span className="ml-2 text-xs text-gray-400 uppercase">{c.language}</span>
              </div>
              <div className="text-xs text-gray-400">
                {c.owner === 'human' ? '👤 Human' : '🤖 Bot'} · {new Date(c.updated_at).toLocaleTimeString()}
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
