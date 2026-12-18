import { useState } from 'react'
import { checkForward, formatDate, type CheckResult } from './api'

const VERDICT: Record<CheckResult['verdict'], { label: string; tone: string }> = {
  match: { label: 'Matches the official circular', tone: 'ok' },
  edited: { label: 'Edited copy', tone: 'bad' },
  outdated: { label: 'Outdated: a newer circular exists', tone: 'warn' },
  not_found: { label: 'Not on the official list', tone: 'neutral' },
  needs_confirmation: { label: 'Please confirm the circular number', tone: 'warn' },
}

const EMPTY = { number: '', issued_on: '', subject: '', type: 'rescheduled', claimed_old_date: '', claimed_date: '' }

export function ForwardCheck() {
  const [form, setForm] = useState(EMPTY)
  const [result, setResult] = useState<CheckResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const set = (k: keyof typeof EMPTY) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm({ ...form, [k]: e.target.value })

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      setResult(await checkForward(form))
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const v = result ? VERDICT[result.verdict] : null
  return (
    <section className="card">
      <h3>Is this forward true?</h3>
      <p className="muted">Type what the forwarded circular says. (Photo upload works once the AWS vision model is connected.)</p>
      <form onSubmit={submit} className="grid">
        <label>Circular number<input value={form.number} onChange={set('number')} placeholder="847/2026" /></label>
        <label>Date on circular<input value={form.issued_on} onChange={set('issued_on')} placeholder="30/10/2026" /></label>
        <label className="wide">Subject<input value={form.subject} onChange={set('subject')} placeholder="Exams of 31.10.2026 rescheduled" /></label>
        <label>What it claims
          <select value={form.type} onChange={set('type')}>
            <option value="rescheduled">Exam moved</option>
            <option value="postponed">Exam postponed</option>
            <option value="cancelled">Exam cancelled</option>
            <option value="extended">Deadline extended</option>
          </select>
        </label>
        <label>Original date<input value={form.claimed_old_date} onChange={set('claimed_old_date')} placeholder="31/10/2026" /></label>
        <label>New date it claims<input value={form.claimed_date} onChange={set('claimed_date')} placeholder="11/11/2026" /></label>
        <button disabled={busy}>{busy ? 'Checking…' : 'Check'}</button>
      </form>

      {error && <p className="warn-text">{error}</p>}
      {result && v && (
        <div className={`verdict ${v.tone}`}>
          <h4>{v.label}</h4>
          <p>{result.message}</p>
          {result.diffs.length > 0 && (
            <table>
              <thead><tr><th>Field</th><th>Forward says</th><th>Official says</th></tr></thead>
              <tbody>
                {result.diffs.map((d) => (
                  <tr key={d.field}><td>{d.field}</td><td className="bad-text">{d.forward ?? '—'}</td><td>{d.official ?? '—'}</td></tr>
                ))}
              </tbody>
            </table>
          )}
          {result.official?.source_url && (
            <p><a href={result.official.source_url} target="_blank" rel="noreferrer">Open official circular {result.official.number}</a> · {formatDate(result.official.issued_on)}</p>
          )}
          {result.candidates.length > 0 && (
            <p className="muted">Closest official circulars: {result.candidates.map((c) => c.number ?? c.subject.slice(0, 40)).join(', ')}</p>
          )}
        </div>
      )}
    </section>
  )
}
