import { useEffect, useState } from 'react'
import { opsApi, BrandConfig } from '../services/api'
import Spinner from '../components/Spinner'

const ALL_ACTIONS = ['reattempt', 'address', 'prepaid', 'rto', 'opt_out']
const ALL_LANGS = ['en', 'hinglish', 'hi', 'ta']
const ACTION_LABEL: Record<string, string> = {
  reattempt: 'Re-attempt', address: 'Address update', prepaid: 'Prepaid switch',
  rto: 'Return (RTO)', opt_out: 'Opt-out',
}

export default function BrandsPage() {
  const [brands, setBrands] = useState<BrandConfig[]>([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState<string | null>(null)
  const [msg, setMsg] = useState('')

  function load() {
    setLoading(true)
    opsApi.listBrands().then(setBrands).catch(() => setBrands([])).finally(() => setLoading(false))
  }
  useEffect(() => { load() }, [])

  function toggle(list: string[], v: string): string[] {
    return list.includes(v) ? list.filter(x => x !== v) : [...list, v]
  }

  async function save(b: BrandConfig) {
    setSaving(b.id)
    setMsg('')
    try {
      await opsApi.updateBrand(b.id, {
        tone: b.tone,
        supported_languages: b.supported_languages,
        allowed_actions: b.allowed_actions,
      })
      setMsg(`Saved ${b.name}`)
    } catch (e: any) {
      setMsg(`Failed: ${e.message}`)
    } finally {
      setSaving(null)
    }
  }

  return (
    <div className="p-6 max-w-5xl brands">
      <h1 className="text-lg font-semibold text-gray-900 mb-1">Brand settings</h1>
      <p className="text-sm text-gray-500 mb-5">
        Brands can narrow supported actions and languages — they can never loosen global safety rules.
      </p>

      {msg && (
        <p className="text-xs mb-4 rounded-lg px-3 py-2 border border-gray-200 bg-gray-50 text-gray-700">{msg}</p>
      )}

      {loading ? (
        <div className="flex justify-center py-16"><Spinner size={8} /></div>
      ) : brands.length === 0 ? (
        <p className="text-sm text-gray-400">
          No brands yet — run an NDR import to seed brand records from the TMS.
        </p>
      ) : (
        <div className="space-y-4">
          {brands.map((b, i) => (
            <div key={b.id} className="bg-white border border-gray-200 rounded-xl p-4">
              <div className="flex items-center gap-3 mb-3">
                <span className="font-medium text-gray-800 text-sm">{b.name}</span>
                <input
                  value={b.tone}
                  onChange={e => setBrands(prev => prev.map(x => x.id === b.id ? { ...x, tone: e.target.value } : x))}
                  placeholder="tone"
                  className="border border-gray-200 rounded-lg px-2 py-1 text-xs w-32"
                />
                <button
                  onClick={() => save(brands[i])}
                  disabled={saving === b.id}
                  className="ml-auto text-xs bg-red-500 hover:bg-red-600 disabled:opacity-50 text-white px-3 py-1.5 rounded-lg"
                >
                  {saving === b.id ? 'Saving…' : 'Save'}
                </button>
              </div>

              <div className="grid sm:grid-cols-2 gap-4">
                <div>
                  <p className="text-xs text-gray-500 mb-1.5">Allowed actions</p>
                  <div className="flex flex-wrap gap-1.5">
                    {ALL_ACTIONS.map(a => (
                      <button
                        key={a}
                        onClick={() => setBrands(prev => prev.map(x => x.id === b.id
                          ? { ...x, allowed_actions: toggle(x.allowed_actions, a) } : x))}
                        className={`text-xs px-2 py-1 rounded-full border transition ${
                          b.allowed_actions.includes(a)
                            ? 'bg-red-50 border-red-300 text-red-600'
                            : 'bg-white border-gray-200 text-gray-400'
                        }`}
                      >
                        {ACTION_LABEL[a]}
                      </button>
                    ))}
                  </div>
                </div>
                <div>
                  <p className="text-xs text-gray-500 mb-1.5">Languages</p>
                  <div className="flex flex-wrap gap-1.5">
                    {ALL_LANGS.map(l => (
                      <button
                        key={l}
                        onClick={() => setBrands(prev => prev.map(x => x.id === b.id
                          ? { ...x, supported_languages: toggle(x.supported_languages, l) } : x))}
                        className={`text-xs px-2 py-1 rounded-full border transition ${
                          b.supported_languages.includes(l)
                            ? 'bg-blue-50 border-blue-300 text-blue-600'
                            : 'bg-white border-gray-200 text-gray-400'
                        }`}
                      >
                        {l}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
