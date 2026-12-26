import { useEffect, useState } from 'react'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, LabelList } from 'recharts'
import { opsApi, Analytics, ReasonBreakdown } from '../services/api'
import Spinner from '../components/Spinner'

function MetricCard({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <div className="bg-white border border-gray-200 rounded-xl p-4">
      <p className="text-xs text-gray-500 mb-1">{label}</p>
      <p className="text-2xl font-bold text-gray-900">{value}</p>
      {sub && <p className="text-xs text-gray-400 mt-0.5">{sub}</p>}
    </div>
  )
}



export default function AnalyticsPage() {
  const [data, setData] = useState<Analytics | null>(null)
  const [reasons, setReasons] = useState<ReasonBreakdown[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([opsApi.analytics(), opsApi.byReason()])
      .then(([a, r]) => { setData(a); setReasons(r) })
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <div className="flex justify-center items-center h-64"><Spinner size={8} /></div>
  if (!data) return <div className="p-6 text-red-500">Failed to load analytics</div>

  return (
    <div className="p-6 max-w-6xl analytics">
      <h1 className="text-lg font-semibold text-gray-900 mb-5">Analytics</h1>
      <p className="text-sm text-slate-600 -mt-3 mb-6">Delivery exceptions and confirmed transport system actions</p>

      {/* Key metrics */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-4">
        <MetricCard label="Total NDRs" value={data.total_ndrs} />
        <MetricCard
          label="Contacted"
          value={data.contacted}
          sub={`${(data.contact_rate * 100).toFixed(1)}% of total`}
        />
        <MetricCard
          label="Resolved"
          value={data.resolved}
          sub="Verified TMS action"
        />
        <MetricCard
          label="Resolution rate"
          value={`${(data.rescue_rate * 100).toFixed(1)}%`}
          sub="Resolved / total NDRs"
        />
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-4">
        <MetricCard label="Opted out" value={data.opted_out} sub="STOP requests" />
        <MetricCard label="Handed off" value={data.handed_off} sub="To desk agent" />
        <MetricCard label="Human owned" value={data.human_owned} sub="Currently with agent" />
        <MetricCard
          label="Bot-managed"
          value={data.contacted - data.human_owned - data.opted_out}
          sub="Still with bot"
        />
      </div>

      {/* Reason breakdown */}
      {reasons.length > 0 && (
        <div className="bg-white border border-gray-200 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-gray-700 mb-4">NDRs by failure reason</h2>
          <ResponsiveContainer width="100%" height={270}>
            <BarChart data={reasons} layout="vertical" margin={{ right: 44 }}>
              <XAxis type="number" hide />
              <YAxis type="category" dataKey="reason" width={124} axisLine={false} tickLine={false}
                tick={{fontSize: 12, fill:'#475569'}}
                tickFormatter={v => v.replace('CUSTOMER_', '').replace('_REQUESTED','').replace(/_/g, ' ').toLowerCase().replace(/^cod/, 'COD')} />
              <Tooltip
                formatter={(v: number) => [v, 'NDRs']}
                labelFormatter={l => l.replace(/_/g, ' ')}
              />
              <Bar dataKey="count" fill="#355584" barSize={20} radius={[0, 5, 5, 0]}>
                <LabelList dataKey="count" position="right" fontSize={13} fill="#334155" />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      <p className="text-xs text-gray-400 mt-6 leading-relaxed">
        <strong>Notes:</strong> "Resolved" = verified corrective TMS action (reattempt, address, prepaid) or confirmed return.
        Resolution rate = resolved ÷ total NDRs. Verified rescue % (actual deliveries) requires downstream courier evidence — not yet available.
        Opted-out and polite-closure counts are shown separately and not included in resolution rate.
      </p>
    </div>
  )
}
