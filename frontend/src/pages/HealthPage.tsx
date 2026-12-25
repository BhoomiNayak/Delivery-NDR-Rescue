import { useEffect, useState } from 'react'
import { opsApi, IntegrationHealth } from '../services/api'
import { CheckCircle, AlertCircle, RefreshCw } from 'lucide-react'
import Spinner from '../components/Spinner'

function HealthRow({ label, value, warn }: { label: string; value: number; warn?: boolean }) {
  return (
    <div className="flex items-center justify-between py-3 border-b border-gray-100 last:border-0">
      <div className="flex items-center gap-2">
        {value > 0 && warn
          ? <AlertCircle size={15} className="text-orange-400" />
          : <CheckCircle size={15} className="text-green-400" />
        }
        <span className="text-sm text-gray-700">{label}</span>
      </div>
      <span className={`text-sm font-medium ${value > 0 && warn ? 'text-orange-600' : 'text-gray-600'}`}>
        {value}
      </span>
    </div>
  )
}

export default function HealthPage() {
  const [health, setHealth] = useState<IntegrationHealth | null>(null)
  const [loading, setLoading] = useState(true)
  const [ingestMsg, setIngestMsg] = useState('')
  const [ingesting, setIngesting] = useState(false)

  function load() {
    setLoading(true)
    opsApi.integrationHealth()
      .then(setHealth)
      .finally(() => setLoading(false))
  }

  useEffect(() => { load() }, [])

  async function handleIngest() {
    setIngesting(true)
    setIngestMsg('')
    try {
      const r = await opsApi.triggerIngest()
      setIngestMsg(`Imported ${r.new} new NDRs across ${r.pages} pages`)
      load()
    } catch (e: any) {
      setIngestMsg('Failed: ' + e.message)
    } finally {
      setIngesting(false)
    }
  }

  return (
    <div className="p-6 max-w-xl">
      <div className="flex items-center justify-between mb-5">
        <h1 className="text-lg font-semibold text-gray-900">System Health</h1>
        <button onClick={load} className="flex items-center gap-1.5 text-xs text-gray-500 hover:text-gray-700">
          <RefreshCw size={13} /> Refresh
        </button>
      </div>

      {loading ? (
        <div className="flex justify-center py-16"><Spinner size={8} /></div>
      ) : health ? (
        <div className="bg-white border border-gray-200 rounded-xl px-5 mb-6">
          <HealthRow label="Pending TMS writes" value={health.pending_tms_writes} warn />
          <HealthRow label="Failed TMS writes" value={health.failed_tms_writes} warn />
          <HealthRow label="Pending opt-out syncs" value={health.pending_opt_out_syncs} warn />
        </div>
      ) : (
        <p className="text-red-500 text-sm mb-6">Failed to load health data</p>
      )}

      <div className="bg-white border border-gray-200 rounded-xl p-5">
        <h2 className="text-sm font-semibold text-gray-700 mb-3">Manual Controls</h2>
        <button
          onClick={handleIngest} disabled={ingesting}
          className="w-full bg-red-500 hover:bg-red-600 disabled:opacity-50 text-white text-sm font-medium py-2 rounded-lg"
        >
          {ingesting ? 'Importing…' : 'Import NDRs from TMS'}
        </button>
        {ingestMsg && (
          <p className="text-xs text-green-700 bg-green-50 rounded-lg px-3 py-2 mt-3">{ingestMsg}</p>
        )}
        <p className="text-xs text-gray-400 mt-3 leading-relaxed">
          Runs the paginated NDR importer for all tenants. The worker also polls automatically every 60 seconds.
        </p>
      </div>
    </div>
  )
}
