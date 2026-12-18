export type CircularRef = {
  key: string
  number: string | null
  issued_on: string | null
  subject: string
  source_url: string | null
}

export type Fact = {
  fact_id: string
  type: string
  old_date: string | null
  new_date: string | null
  description: string
  quote: string | null
  confidence: number
  circular: CircularRef
  replaced_by: CircularRef | null
}

export type MapItem = {
  topic: string
  session: string | null
  status: 'upcoming' | 'past' | 'open' | 'closed' | 'conflict' | 'cancelled' | 'no_date'
  current: Fact[]
  conflicts: Fact[]
  history: Fact[]
}

export type GraphData = {
  nodes: { data: { id: string; kind: string; label: string } }[]
  edges: { data: { source: string; target: string; rel: string } }[]
}

export type CohortMap = {
  cohort: string
  today: string
  items: MapItem[]
  fake_warnings: Fact[]
  plan: { accepted: { text: string; fact_ids: string[] }[]; rejected: { text: string; reasons: string[] }[] } | null
  graph: GraphData
  data_source: string
}

export type Options = { programmes: string[]; patterns: string[]; semesters: number[]; data_source: string }

export type CheckResult = {
  verdict: 'match' | 'edited' | 'outdated' | 'not_found' | 'needs_confirmation'
  message: string
  checked_at: string
  official: CircularRef | null
  latest: CircularRef | null
  diffs: { field: string; forward: string | null; official: string | null }[]
  candidates: CircularRef[]
}

export type Cohort = { programme: string; branch: string; pattern: string; semester: string }

const BASE = import.meta.env.VITE_API_BASE ?? ''

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, init)
  const body = await res.json()
  if (!res.ok) throw new Error(body.error ?? `Request failed (${res.status})`)
  return body as T
}

export const getOptions = () => call<Options>('/api/options')

export function getMap(c: Cohort, today?: string) {
  const q = new URLSearchParams({ programme: c.programme, pattern: c.pattern, semester: c.semester })
  if (c.branch) q.set('branch', c.branch)
  if (today) q.set('today', today)
  return call<CohortMap>(`/api/map?${q}`)
}

export function checkForward(body: Record<string, string>) {
  return call<CheckResult>('/api/check', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(body),
  })
}

export function formatDate(iso: string | null): string {
  if (!iso) return '—'
  const d = new Date(`${iso}T00:00:00`)
  return d.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })
}
