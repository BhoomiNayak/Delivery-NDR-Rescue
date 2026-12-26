import { useEffect, useState } from 'react'
import { opsApi, IntegrationHealth } from '../services/api'
import { CheckCircle, AlertCircle, RefreshCw, Wifi, WifiOff } from 'lucide-react'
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

type TmsStatus = { ok: boolean; tms_key_prefix?: string; sample_total?: number; tms_status?: number; error?: string }

export default function HealthPage() {
  const [health, setHealth] = useState<IntegrationHealth | null>(null)
  const [tms, setTms] = useState<TmsStatus | null>(null)
  const [loading, setLoading] = useState(true)
  const [ingestMsg, setIngestMsg] = useState('')
  const [ingestError, setIngestError] = useState('')
  const [ingesting, setIngesting] = useState(false)

  function load() {
    setLoading(true)
    Promise.all([
      opsApi.integrationHealth().then(setHealth).catch(() => setHealth(null)),
      opsApi.tmsHealth().then(setTms).catch(() => setTms({ ok: false, error: 'Could not reach TMS health endpoint' })),
    ]).finally(() => setLoading(false))
  }

  useEffect(() => { load() }, [])

  async function handleIngest() {
    setIngesting(true)
    setIngestMsg('')
    setIngestError('')
    try {
      const r = await opsApi.triggerIngest()
      setIngestMsg((r as any).message ?? `Imported ${(r as any).new ?? 0} new NDRs across ${(r as any).pages ?? 0} pages.`)
      load()
    } catch (e: any) {
      setIngestError(e.message || 'Unknown error')
    } finally {
      setIngesting(false)
    }
  }

  return (
    <div className="p-6 max-w-4xl health">
      <div className="flex items-center justify-between mb-5">
        <h1 className="text-lg font-semibold text-gray-900">System Health</h1>
        <button onClick={load} className="flex items-center gap-1.5 text-xs text-gray-500 hover:text-gray-700">
          <RefreshCw size={13} /> Refresh
        </button>
      </div>

      {/* TMS connectivity */}
      <div className="bg-white border border-gray-200 rounded-xl px-5 py-4 mb-4">
        <h2 className="text-sm font-semibold text-gray-700 mb-3">TMS Connection</h2>
        {loading ? (
          <div className="flex justify-center py-4"><Spinner size={6} /></div>
        ) : tms ? (
          <div className="flex items-start gap-3">
            {tms.ok
              ? <Wifi size={18} className="text-green-500 mt-0.5 shrink-0" />
              : <WifiOff size={18} className="text-red-500 mt-0.5 shrink-0" />
            }
            <div>
              {tms.ok ? (
                <>
                  <p className="text-sm text-green-700 font-medium">Connected</p>
                  <p className="text-xs text-gray-500 mt-0.5">
                    Key: {tms.tms_key_prefix} &nbsp;·&nbsp; NDRs visible: {tms.sample_total ?? '—'}
                  </p>
                </>
              ) : (
                <>
                  <p className="text-sm text-red-700 font-medium">
                    Not connected {tms.tms_status ? `(HTTP ${tms.tms_status})` : ''}
                  </p>
                  {tms.tms_key_prefix && (
                    <p className="text-xs text-gray-500 mt-0.5">Key used: {tms.tms_key_prefix}</p>
                  )}
                  {tms.error && (
                    <p className="text-xs text-red-600 mt-1 font-mono break-all">{tms.error}</p>
                  )}
                  <p className="text-xs text-gray-500 mt-2">
                    The TMS key stored for your tenant may be wrong or expired.
                    Set the correct key in Railway → <code className="bg-gray-100 px-1 rounded">TMS_API_KEY</code> and redeploy,
                    or contact your TMS administrator.
                  </p>
                </>
              )}
            </div>
          </div>
        ) : (
          <p className="text-sm text-red-500">Failed to load TMS status</p>
        )}
      </div>

      {/* Integration queue health */}
      {!loading && health && (
        <div className="bg-white border border-gray-200 rounded-xl px-5 mb-4 pt-5">
          <h2 className="font-semibold mb-2">Synchronization queue</h2>
          <HealthRow label="Pending TMS writes" value={health.pending_tms_writes} warn />
          <HealthRow label="Failed TMS writes" value={health.failed_tms_writes} warn />
          <HealthRow label="Pending opt-out syncs" value={health.pending_opt_out_syncs} warn />
        </div>
      )}

      {/* Manual ingest */}
      <div className="bg-white border border-gray-200 rounded-xl p-5">
        <h2 className="text-sm font-semibold text-gray-700 mb-3">Manual import</h2>
        <button
          onClick={handleIngest} disabled={ingesting}
          className="px-5 bg-red-500 hover:bg-red-600 disabled:opacity-50 text-white text-sm font-medium py-2 rounded-lg"
        >
          {ingesting ? 'Importing…' : 'Import NDRs from TMS'}
        </button>
        {ingestMsg && (
          <p className="text-xs text-green-700 bg-green-50 rounded-lg px-3 py-2 mt-3">{ingestMsg}</p>
        )}
        {ingestError && (
          <p className="text-xs text-red-700 bg-red-50 rounded-lg px-3 py-2 mt-3 font-mono break-all">{ingestError}</p>
        )}
        <p className="text-xs text-gray-400 mt-3 leading-relaxed">
          Runs the paginated NDR importer. The worker also polls automatically every 60 seconds.
        </p>
      </div>
    </div>
  )
}
