const BASE = '/api'

function getToken() {
  return localStorage.getItem('desk_token') || ''
}

function authHeaders(): HeadersInit {
  return { Authorization: `Bearer ${getToken()}`, 'Content-Type': 'application/json' }
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${BASE}${path}`, {
    ...init,
    headers: { ...authHeaders(), ...(init?.headers || {}) },
  })
  if (!resp.ok) {
    const text = await resp.text()
    throw new Error(`API ${resp.status}: ${text}`)
  }
  return resp.json() as Promise<T>
}

export interface ConvSummary {
  id: string
  awb: string
  state: string
  language: string
  owner: string
  updated_at: string
}

export interface Message {
  id: string
  seq: number
  sender: string
  text: string
  created_at: string
}

export interface ConvDetail extends ConvSummary {
  messages: Message[]
  shipment: { awb: string; brand: string; status: string; payment_mode: string; cod_amount: number; address: Record<string, string> } | null
  ndr: { ndr_id: string; reason_code: string; attempt_no: number; outreach_status: string } | null
}

export interface Analytics {
  total_ndrs: number
  contacted: number
  resolved: number
  opted_out: number
  rescue_rate: number
}

export const opsApi = {
  listConversations: (params = '') => apiFetch<ConvSummary[]>(`/ops/conversations${params}`),
  getConversation: (id: string) => apiFetch<ConvDetail>(`/ops/conversations/${id}`),
  takeover: (id: string) => apiFetch(`/ops/conversations/${id}/takeover`, { method: 'POST', body: '{}' }),
  release: (id: string) => apiFetch(`/ops/conversations/${id}/release`, { method: 'POST', body: '{}' }),
  sendMessage: (id: string, text: string) => apiFetch<Message>(`/ops/conversations/${id}/messages`, {
    method: 'POST', body: JSON.stringify({ text }),
  }),
  analytics: () => apiFetch<Analytics>('/ops/analytics/overview'),
}
