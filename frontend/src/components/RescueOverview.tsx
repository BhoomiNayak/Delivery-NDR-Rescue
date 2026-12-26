import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ArrowUpRight, CheckCheck, Headset, Timer } from 'lucide-react'
import { opsApi, Analytics, ReasonBreakdown } from '../services/api'

const colors = ['#3658ac', '#008478', '#d58a21', '#9461bd', '#d94c59']
const fmt = (n: number) => n.toLocaleString('en-IN')

export default function RescueOverview({ refresh, labels }: {
  refresh: number
  labels: Record<string, string>
}) {
  const [stats, setStats] = useState<Analytics>()
  const [mix, setMix] = useState<ReasonBreakdown[]>([])
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    let active = true
    Promise.all([opsApi.analytics(), opsApi.byReason()]).then(([overview, reasons]) => {
      if (!active) return
      setStats(overview)
      setMix([...reasons].sort((a,b) => b.count - a.count))
      setFailed(false)
    }).catch(() => { if (active) setFailed(true) })
    return () => { active = false }
  }, [refresh])

  if (failed) return <p role="status" className="mb-4">Overview unavailable. Refresh to retry.</p>
  if (!stats) return <div className="h-44 mb-6 bg-slate-100 rounded-2xl animate-pulse" aria-label="Loading overview" />
  const pct = Math.round(stats.contact_rate * 1000) / 10
  return (
    <section className="pilot" aria-label="Pilot overview, all NDRs">
      <div className="coverage">
        <div className="meter" style={{background: 'conic-gradient(#63e5c6 ' + pct + '%, #39506b 0)'}}>
          <span>{stats.total_ndrs ? pct + '%' : '—'}</span>
        </div>
        <div>
          <p className="text-sm text-teal-200 font-medium">Outreach coverage</p>
          <div className="text-3xl font-semibold tracking-tight my-1">{fmt(stats.contacted)} <span className="text-base font-normal text-slate-300">of {fmt(stats.total_ndrs)}</span></div>
          <p className="text-sm text-slate-200">NDRs contacted</p>
        </div>
        <div className="summary-line">
          <span title="Verified TMS actions including returns"><CheckCheck/>Resolved <b>{fmt(stats.resolved)}</b></span>
          <span><Headset/>Handed off <b>{fmt(stats.handed_off)}</b></span>
          <span><Timer/>Median <b>{stats.median_resolution_minutes == null ? '—' : stats.median_resolution_minutes + ' min'}</b></span>
        </div>
      </div>
      <div className="mix">
        <div className="flex items-center justify-between gap-2">
          <h2 className="font-semibold">Why deliveries failed</h2>
          <Link className="inline-flex items-center text-sm font-medium text-blue-800 hover:underline" to="/analytics">Analytics <ArrowUpRight size={16}/></Link>
        </div>
        {mix.length ? <>
          <div className="flex gap-0.5 h-4 rounded-md overflow-hidden my-4" aria-hidden="true">
            {mix.map((r,i) => <div key={r.reason} style={{flex:r.count, background:colors[i%colors.length]}}/>)}
          </div>
          <ul className="flex flex-wrap gap-x-5 gap-y-2 text-sm text-slate-600">
            {mix.map((r,i) => <li key={r.reason} className="inline-flex items-center gap-2">
              <span className="w-2 h-2 rounded-sm" style={{background:colors[i%colors.length]}}/>
              {labels[r.reason] ?? r.reason} <strong className="text-slate-900">{fmt(r.count)}</strong>
            </li>)}
          </ul>
        </> : <p className="mt-4">No failure reasons recorded.</p>}
      </div>
    </section>
  )
}
