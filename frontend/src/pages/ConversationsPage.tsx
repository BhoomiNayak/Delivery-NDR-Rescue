import { useEffect, useState, useCallback } from 'react'
import { Link } from 'react-router-dom'
import { RefreshCw, Download } from 'lucide-react'
import { opsApi, ConvSummary } from '../services/api'
import StatusBadge from '../components/StatusBadge'
import Spinner from '../components/Spinner'

const LANG_LABEL: Record<string, string> = {
  en: 'EN', hinglish: 'HG', hi: 'HI', ta: 'TA',
}

const REASON_SHORT: Record<string, string> = {
  CUSTOMER_NOT_REACHABLE: 'Not reachable',
  FUTURE_DELIVERY_REQUESTED: 'Future delivery',
  ADDRESS_ISSUE: 'Address issue',
  CUSTOMER_REFUSED: 'Refused',
  COD_NOT_READY: 'COD not ready',
}

export default function ConversationsPage() {
  const [convs, setConvs] = useState<ConvSummary[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [ingesting, setIngesting] = useState(false)
  const [error, setError] = useState('')
  const [ingestMsg, setIngestMsg] = useState('')

  // Filters
  const [searchAwb, setSearchAwb] = useState('')
  const [filterState, setFilterState] = useState('')
  const [filterLang, setFilterLang] = useState('')
  const [filterOwner, setFilterOwner] = useState('')
  const [page, setPage] = useState(1)
  const PER_PAGE = 50

  const load = useCallback(() => {
    setLoading(true)
    setError('')
    const params = new URLSearchParams()
    params.set('page', String(page))
    params.set('per_page', String(PER_PAGE))
    if (searchAwb) params.set('awb', searchAwb)
    if (filterState) params.set('state', filterState)
    if (filterLang) params.set('language', filterLang)
    if (filterOwner) params.set('owner', filterOwner)
    opsApi.listConversations('?' + params.toString())
      .then(setConvs)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false))
    opsApi.countConversations().then(d => setTotal(d.total)).catch(() => {})
  }, [page, searchAwb, filterState, filterLang, filterOwner])

  useEffect(() => { load() }, [load])

  async function handleIngest() {
    setIngesting(true)
    setIngestMsg('')
    try {
      const r = await opsApi.triggerIngest()
      setIngestMsg(`Ingested ${r.new} new NDRs across ${r.pages} pages`)
      load()
    } catch (e: any) {
      setIngestMsg('Ingest failed: ' + e.message)
    } finally {
      setIngesting(false)
    }
  }

  return (
    <div className="p-6">
      {/* Header */}
      <div className="flex items-center justify-between mb-5">
        <div>
          <h1 className="text-lg font-semibold text-gray-900">Conversations</h1>
          <p className="text-sm text-gray-500">{total} total</p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={load}
            className="flex items-center gap-1.5 text-xs border border-gray-300 rounded-lg px-3 py-1.5 hover:bg-gray-50 text-gray-600"
          >
            <RefreshCw size={13} /> Refresh
          </button>
          <button
            onClick={handleIngest} disabled={ingesting}
            className="flex items-center gap-1.5 text-xs bg-red-500 hover:bg-red-600 disabled:opacity-50 text-white rounded-lg px-3 py-1.5"
          >
            <Download size={13} /> {ingesting ? 'Ingesting…' : 'Import NDRs'}
          </button>
        </div>
      </div>

      {ingestMsg && (
        <p className="text-xs text-green-700 bg-green-50 border border-green-200 rounded-lg px-3 py-2 mb-4">
          {ingestMsg}
        </p>
      )}

      {/* Filters */}
      <div className="flex flex-wrap gap-2 mb-4">
        <input
          value={searchAwb} onChange={e => { setSearchAwb(e.target.value); setPage(1) }}
          placeholder="Search AWB…"
          className="border border-gray-200 rounded-lg px-3 py-1.5 text-sm w-44 focus:outline-none focus:ring-2 focus:ring-red-300"
        />
        <select value={filterState} onChange={e => { setFilterState(e.target.value); setPage(1) }}
          className="border border-gray-200 rounded-lg px-3 py-1.5 text-sm text-gray-600 focus:outline-none focus:ring-2 focus:ring-red-300">
          <option value="">All states</option>
          {['contacted','collecting','awaiting_confirmation','applying','verified','opted_out','closed','handed_off'].map(s => (
            <option key={s} value={s}>{s.replace(/_/g,' ')}</option>
          ))}
        </select>
        <select value={filterLang} onChange={e => { setFilterLang(e.target.value); setPage(1) }}
          className="border border-gray-200 rounded-lg px-3 py-1.5 text-sm text-gray-600 focus:outline-none focus:ring-2 focus:ring-red-300">
          <option value="">All languages</option>
          <option value="en">English</option>
          <option value="hinglish">Hinglish</option>
          <option value="hi">Hindi</option>
          <option value="ta">Tamil</option>
        </select>
        <select value={filterOwner} onChange={e => { setFilterOwner(e.target.value); setPage(1) }}
          className="border border-gray-200 rounded-lg px-3 py-1.5 text-sm text-gray-600 focus:outline-none focus:ring-2 focus:ring-red-300">
          <option value="">All owners</option>
          <option value="bot">Bot</option>
          <option value="human">Human</option>
        </select>
      </div>

      {error && <p className="text-red-500 text-sm mb-3">{error}</p>}

      {loading ? (
        <div className="flex justify-center py-16"><Spinner size={8} /></div>
      ) : convs.length === 0 ? (
        <div className="text-center py-16">
          <p className="text-gray-400 text-sm">No conversations yet.</p>
          <p className="text-gray-400 text-xs mt-1">Click "Import NDRs" to fetch shipments from TMS.</p>
        </div>
      ) : (
        <>
          <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-gray-100 bg-gray-50 text-xs text-gray-500 uppercase tracking-wide">
                  <th className="text-left px-4 py-3">AWB</th>
                  <th className="text-left px-4 py-3">Reason</th>
                  <th className="text-left px-4 py-3">State</th>
                  <th className="text-left px-4 py-3">Lang</th>
                  <th className="text-left px-4 py-3">Owner</th>
                  <th className="text-left px-4 py-3">Updated</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-50">
                {convs.map(c => (
                  <tr key={c.id} className="hover:bg-gray-50 transition-colors">
                    <td className="px-4 py-3">
                      <Link to={`/conversations/${c.id}`} className="font-mono text-xs text-red-600 hover:underline">
                        {c.awb}
                      </Link>
                    </td>
                    <td className="px-4 py-3 text-xs text-gray-500">
                      {REASON_SHORT[c.reason_code ?? ''] ?? c.reason_code ?? '—'}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge label={c.state} />
                    </td>
                    <td className="px-4 py-3">
                      <span className="text-xs bg-gray-100 text-gray-600 px-1.5 py-0.5 rounded font-mono">
                        {LANG_LABEL[c.language] ?? c.language}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-xs text-gray-500">
                      {c.owner === 'human' ? '👤 Human' : '🤖 Bot'}
                    </td>
                    <td className="px-4 py-3 text-xs text-gray-400">
                      {c.updated_at ? new Date(c.updated_at).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit' }) : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {/* Pagination */}
          <div className="flex items-center justify-between mt-4 text-xs text-gray-500">
            <span>Showing {(page - 1) * PER_PAGE + 1}–{Math.min(page * PER_PAGE, total)} of {total}</span>
            <div className="flex gap-2">
              <button disabled={page === 1} onClick={() => setPage(p => p - 1)}
                className="px-3 py-1.5 border border-gray-200 rounded-lg disabled:opacity-40 hover:bg-gray-50">
                Previous
              </button>
              <button disabled={page * PER_PAGE >= total} onClick={() => setPage(p => p + 1)}
                className="px-3 py-1.5 border border-gray-200 rounded-lg disabled:opacity-40 hover:bg-gray-50">
                Next
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
