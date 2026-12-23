import { useEffect, useState } from 'react'
import { opsApi, Analytics } from '../services/api'

export default function AnalyticsPage() {
  const [data, setData] = useState<Analytics | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    opsApi.analytics().then(setData).finally(() => setLoading(false))
  }, [])

  if (loading) return <div className="p-6 text-gray-400">Loading…</div>
  if (!data) return <div className="p-6 text-red-500">Failed to load analytics</div>

  const metrics = [
    { label: 'Total NDRs', value: data.total_ndrs },
    { label: 'Contacted', value: data.contacted },
    { label: 'Resolved', value: data.resolved },
    { label: 'Opted Out', value: data.opted_out },
    { label: 'Rescue Rate', value: `${(data.rescue_rate * 100).toFixed(1)}%` },
  ]

  return (
    <div className="p-6">
      <h1 className="text-xl font-semibold text-gray-800 mb-6">Analytics Overview</h1>
      <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
        {metrics.map(m => (
          <div key={m.label} className="bg-white border border-gray-200 rounded-lg p-4">
            <p className="text-xs text-gray-500 mb-1">{m.label}</p>
            <p className="text-2xl font-bold text-gray-800">{m.value}</p>
          </div>
        ))}
      </div>
      <p className="text-xs text-gray-400 mt-6">
        Note: "Resolved" = verified corrective action or confirmed return. 
        Rescue rate = resolved / total. Verified deliveries require downstream evidence.
      </p>
    </div>
  )
}
