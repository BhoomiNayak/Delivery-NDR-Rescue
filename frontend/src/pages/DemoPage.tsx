import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Activity, ArrowLeft, Bot, ListChecks, Monitor, Smartphone } from 'lucide-react'
import { ConvDetail, opsApi, TimelineEvent } from '../services/api'
import StatusBadge from '../components/StatusBadge'
import ChatPage from './ChatPage'

const pretty = (s: string) => s.replace(/_/g, ' ')
const clock = (date: string) => new Date(date).toLocaleTimeString('en-IN', { timeZone:'Asia/Kolkata', hour12:false })

export default function DemoPage({ id }: { id: string }) {
  const [data, setData] = useState<{conv: ConvDetail; events: TimelineEvent[]; at:string}>()
  const [stale, setStale] = useState(false)
  const request = useRef(0)
  const refresh = useCallback(async () => {
    const seq = ++request.current
    try {
      const [conv, events] = await Promise.all([opsApi.getConversation(id), opsApi.timeline(id)])
      if (seq !== request.current) return
      setData({conv, events, at:clock(new Date().toISOString())})
      setStale(false)
    } catch {
      if (seq === request.current) setStale(true)
    }
  }, [id])

  useEffect(() => {
    let stopped = false
    let timer: number
    async function poll() {
      if (!document.hidden) await refresh()
      if (!stopped) timer = window.setTimeout(poll, 3000)
    }
    poll()
    return () => { stopped = true; ++request.current; clearTimeout(timer) }
  }, [refresh])

  const conv = data?.conv
  const proposal = conv?.proposal
  const events = [...(data?.events ?? [])].sort((a,b) => Date.parse(b.occurred_at) - Date.parse(a.occurred_at))
  const token = conv?.customer_link.match(/^\/chat\/([^/?#]+)$/)?.[1]

  return <div className="demo">
    <header className="flex flex-wrap items-center gap-3">
      <Link to="/conversations" aria-label="Back to conversations"><ArrowLeft size={20}/></Link>
      <h1 className="font-semibold">Live demo</h1>
      <span className="text-slate-600 text-sm">{conv?.awb}</span>
      <Link to={'/conversations/'+id} className="ml-auto text-sm font-semibold text-blue-800">Open ops desk ↗</Link>
    </header>
    <p className="text-sm text-slate-600">Reply as the customer and watch the desk update. Confirmed changes affect this sandbox shipment.</p>
    {stale && <p role="alert" className="text-amber-800">Updates delayed. Retrying automatically…</p>}
    {!conv || !data ? <p>Loading conversation…</p> :
    <div className="demo-grid">
      <section className="demo-chat">
        <h2><Smartphone size={18}/>Customer chat</h2>
        {token ? <ChatPage demo={{conv, token, refresh, stale}}/> : <p>Chat link unavailable</p>}
      </section>
      <section className="demo-ops">
        <h2><Monitor size={18}/>Operations <span className="ml-auto text-xs font-medium text-slate-600" aria-label="Last sync">Updated {data.at} IST</span></h2>
        <div className="demo-scroll">
          <article>
            <div className="flex flex-wrap items-center gap-2 justify-between">
              <strong>{conv.shipment?.brand} · {conv.shipment?.payment_mode} {conv.shipment?.cod_amount != null && '₹'+conv.shipment.cod_amount}</strong>
              <StatusBadge label={conv.state}/>
            </div>
            <p className="mt-2 text-slate-600">{pretty(conv.ndr?.reason_code ?? conv.reason_code ?? 'Delivery exception')} · Attempt {conv.ndr?.attempt_no ?? '—'}</p>
            <p className="flex flex-wrap gap-2 items-center mt-3"><Bot size={17}/>{conv.owner === 'human' ? 'Human agent' : 'AI agent'} · {conv.language.toUpperCase()} <span className="ml-auto">TMS</span><StatusBadge label={conv.shipment?.status ?? 'Unknown'}/></p>
          </article>
          <article aria-live="polite">
            <h3><ListChecks size={18}/>Proposed action</h3>
            {proposal ? <>
              <div className="flex justify-between gap-2 capitalize"><strong>{pretty(proposal.action_type)}</strong><StatusBadge label={proposal.status}/></div>
              {Object.entries(proposal.payload ?? {}).map(([k,v]) => <p key={k} className="mt-2"><span className="capitalize text-slate-500">{pretty(k)} · </span>{String(v)}</p>)}
              <p className="mt-3 text-slate-600">{proposal.confirmed_at ? 'Confirmed at '+clock(proposal.confirmed_at)+' IST' : 'No confirmation recorded'}</p>
            </> : <p className="text-slate-600">No action proposed yet.</p>}
          </article>
          <article>
            <h3><Activity size={18}/>Shipment timeline <span className="text-slate-500 font-normal">({events.length})</span></h3>
            <ol className="events" aria-live="polite">
              {events.map(e => <li key={e.id}><span>{clock(e.occurred_at)} IST · {e.actor}</span><span className="font-medium">{pretty(e.event_type.toLowerCase())}</span></li>)}
            </ol>
            {!events.length && <p>No events yet.</p>}
          </article>
        </div>
      </section>
    </div>}
  </div>
}
