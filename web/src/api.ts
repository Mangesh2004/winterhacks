export type CircularRef = {
  key: string
  number: string | null
  issued_on: string | null
  subject: string
  source_url: string | null
}

export type RegisterEntry = CircularRef & {
  topics: string[]
  event_types: string[]
  applies_to_all: boolean
  programmes: string[]
  supersedes: string[]
  cites: string[]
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

export type Status = 'upcoming' | 'past' | 'open' | 'closed' | 'conflict' | 'cancelled' | 'no_date'

export type MapItem = {
  topic: string
  session: string | null
  status: Status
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

export type Verdict = 'match' | 'edited' | 'outdated' | 'not_found' | 'needs_confirmation'

/** Plain-English names for the API's codes, served by the API itself. */
export type Labels = {
  topics: Record<string, string>
  event_types: Record<string, string>
  claim_types: string[]
  statuses: Record<Status, string>
  verdicts: Record<Verdict, string>
  data_sources: Record<string, string>
}

export type Options = {
  programmes: string[]
  branches: string[]
  patterns: string[]
  semesters: number[]
  labels: Labels
  data_source: string
}

export type CheckResult = {
  verdict: Verdict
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
  const body = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(body.error ?? `Request failed (${res.status})`)
  return body as T
}

export const getOptions = () => call<Options>('/api/options')

export const getRegister = () =>
  call<{ circulars: RegisterEntry[]; data_source: string }>('/api/circulars')

export function getMap(c: Cohort, today?: string) {
  const q = new URLSearchParams({ programme: c.programme.trim() })
  if (c.branch.trim()) q.set('branch', c.branch.trim())
  if (c.pattern.trim()) q.set('pattern', c.pattern.trim())
  if (c.semester) q.set('semester', c.semester)
  if (today) q.set('today', today)
  return call<CohortMap>(`/api/map?${q}`)
}

function post<T>(path: string, body: unknown) {
  return call<T>(path, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(body),
  })
}

export const checkForward = (form: Record<string, string>) => post<CheckResult>('/api/check', form)

export async function checkImage(file: File) {
  const bytes = new Uint8Array(await file.arrayBuffer())
  let bin = ''
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000))
  return post<CheckResult>('/api/check', { image_base64: btoa(bin) })
}

export function formatDate(iso: string | null): string {
  if (!iso) return '—'
  const d = new Date(`${iso}T00:00:00`)
  return d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
}

export function dateParts(iso: string): { day: string; month: string; year: string; weekday: string } {
  const d = new Date(`${iso}T00:00:00`)
  return {
    day: String(d.getDate()),
    month: d.toLocaleDateString('en-IN', { month: 'short' }),
    year: String(d.getFullYear()),
    weekday: d.toLocaleDateString('en-IN', { weekday: 'long' }),
  }
}
