const BASE = '/api'

export function getToken() {
  return localStorage.getItem('desk_token') || ''
}

function authHeaders(): Record<string, string> {
  return { Authorization: `Bearer ${getToken()}`, 'Content-Type': 'application/json' }
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${BASE}${path}`, {
    ...init,
    headers: { ...authHeaders(), ...(init?.headers as Record<string, string> || {}) },
  })
  if (resp.status === 401) {
    localStorage.removeItem('desk_token')
    window.location.href = '/login'
    throw new Error('Unauthorized')
  }
  if (!resp.ok) {
    const text = await resp.text()
    throw new Error(`API ${resp.status}: ${text.slice(0, 200)}`)
  }
  return resp.json() as Promise<T>
}

// ── Types ─────────────────────────────────────────────────────────────────────

export interface ConvSummary {
  id: string
  awb: string
  state: string
  language: string
  owner: string
  owner_user_id: string | null
  proposal_revision: number
  reason_code: string | null
  created_at: string
  updated_at: string | null
}

export interface Message {
  id: string
  seq: number
  sender: string
  text: string
  created_at: string
}

export interface Shipment {
  awb: string
  brand: string | null
  status: string
  payment_mode: string | null
  cod_amount: number | null
  address: Record<string, string> | null
  opted_out: boolean
  items: Array<{ sku: string; name: string; qty: number }> | null
}

export interface NdrInfo {
  ndr_id: string
  reason_code: string
  attempt_no: number
  outreach_status: string
  attempted_at: string | null
  courier_remark: string | null
}

export interface Proposal {
  id: string
  action_type: string
  revision: number
  status: string
  payload: Record<string, unknown>
  confirmed_at: string | null
}

export interface ConvDetail extends ConvSummary {
  messages: Message[]
  shipment: Shipment | null
  ndr: NdrInfo | null
  proposal: Proposal | null
  customer_link: string
}

export interface Analytics {
  total_ndrs: number
  contacted: number
  resolved: number
  opted_out: number
  handed_off: number
  human_owned: number
  rescue_rate: number
  contact_rate: number
  median_resolution_minutes?: number | null
  resolution_sample_size?: number
  cost_inr_estimate?: number
  inr_per_rescued_estimate?: number
  cost_basis?: string
}

export interface TimelineEvent {
  id: string
  event_type: string
  actor: string
  correlation_id: string | null
  details: Record<string, unknown>
  occurred_at: string
}

export interface BrandConfig {
  id: string
  name: string
  tone: string
  supported_languages: string[]
  allowed_actions: string[]
}

export interface ReasonBreakdown {
  reason: string
  count: number
}

export interface IngestSummary {
  pages: number
  new: number
  updated: number
}

export interface IntegrationHealth {
  pending_tms_writes: number
  failed_tms_writes: number
  pending_opt_out_syncs: number
}

// ── API calls ─────────────────────────────────────────────────────────────────

export const opsApi = {
  listConversations: (params = '') =>
    apiFetch<ConvSummary[]>(`/ops/conversations${params}`),

  countConversations: () =>
    apiFetch<{ total: number }>('/ops/conversations/count'),

  getConversation: (id: string) =>
    apiFetch<ConvDetail>(`/ops/conversations/${id}`),

  takeover: (id: string) =>
    apiFetch<{ owner: string }>(`/ops/conversations/${id}/takeover`, {
      method: 'POST', body: '{}',
    }),

  release: (id: string) =>
    apiFetch<{ owner: string }>(`/ops/conversations/${id}/release`, {
      method: 'POST', body: '{}',
    }),

  sendMessage: (id: string, text: string) =>
    apiFetch<Message>(`/ops/conversations/${id}/messages`, {
      method: 'POST', body: JSON.stringify({ text }),
    }),

  analytics: () => apiFetch<Analytics>('/ops/analytics/overview'),

  byReason: () => apiFetch<ReasonBreakdown[]>('/ops/analytics/by_reason'),

  triggerIngest: () =>
    apiFetch<IngestSummary>('/ops/ingest', { method: 'POST', body: '{}' }),

  integrationHealth: () =>
    apiFetch<IntegrationHealth>('/ops/health/integration'),

  tmsHealth: () =>
    apiFetch<{ ok: boolean; tms_key_prefix?: string; sample_total?: number; tms_status?: number; error?: string }>('/ops/health/tms'),

  timeline: (id: string) =>
    apiFetch<TimelineEvent[]>(`/ops/conversations/${id}/timeline`),

  listBrands: () =>
    apiFetch<BrandConfig[]>('/analytics/brands'),

  updateBrand: (id: string, patch: Partial<Pick<BrandConfig, 'tone' | 'supported_languages' | 'allowed_actions'>>) =>
    apiFetch<BrandConfig>(`/analytics/brands/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(patch),
    }),
}
