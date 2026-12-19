import { useRef, useState } from 'react'
import { checkForward, checkImage, formatDate, type CheckResult, type Labels, type Verdict } from './api'

const TONE: Record<Verdict, string> = {
  match: 'green',
  edited: 'red',
  outdated: 'amber',
  not_found: 'faint',
  needs_confirmation: 'amber',
}

const EMPTY = { number: '', issued_on: '', subject: '', type: '', claimed_old_date: '', claimed_date: '' }

export function ForwardCheck({ labels }: { labels: Labels }) {
  const [form, setForm] = useState({ ...EMPTY, type: labels.claim_types[0] ?? '' })
  const [result, setResult] = useState<CheckResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const file = useRef<HTMLInputElement>(null)

  const set = (k: keyof typeof EMPTY) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm({ ...form, [k]: e.target.value })

  async function run(job: () => Promise<CheckResult>) {
    setBusy(true)
    setError(null)
    setResult(null)
    try {
      setResult(await job())
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  function submit(e: React.FormEvent) {
    e.preventDefault()
    run(() => checkForward(form))
  }

  function onPhoto(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0]
    if (f) run(() => checkImage(f))
    e.target.value = ''
  }

  return (
    <div className="check">
      <section className="forward">
        <p className="kicker">The forward you received</p>
        <h2 className="slip-title">Type what it says</h2>
        <form onSubmit={submit} className="fields">
          <div className="pair">
            <label className="field">
              <span className="field-label">Circular no.<i>number/year</i></span>
              <input className="mono" value={form.number} onChange={set('number')} autoComplete="off" />
            </label>
            <label className="field">
              <span className="field-label">Dated<i>DD/MM/YYYY</i></span>
              <input className="mono" value={form.issued_on} onChange={set('issued_on')} inputMode="numeric" />
            </label>
          </div>
          <label className="field">
            <span className="field-label">Subject line<i>optional</i></span>
            <input value={form.subject} onChange={set('subject')} />
          </label>
          <label className="field">
            <span className="field-label">What it claims</span>
            <select value={form.type} onChange={set('type')}>
              {labels.claim_types.map((t) => (
                <option key={t} value={t}>
                  {labels.event_types[t] ?? t}
                </option>
              ))}
            </select>
          </label>
          <div className="pair">
            <label className="field">
              <span className="field-label">From<i>DD/MM/YYYY</i></span>
              <input className="mono" value={form.claimed_old_date} onChange={set('claimed_old_date')} inputMode="numeric" />
            </label>
            <label className="field">
              <span className="field-label">To<i>DD/MM/YYYY</i></span>
              <input className="mono" value={form.claimed_date} onChange={set('claimed_date')} inputMode="numeric" />
            </label>
          </div>
          <div className="actions">
            <button className="press" disabled={busy}>
              {busy ? 'Checking the register…' : 'Check it'}
            </button>
            <button type="button" className="ghost" disabled={busy} onClick={() => file.current?.click()}>
              or upload a photo
            </button>
            <input ref={file} type="file" accept="image/png,image/jpeg" hidden onChange={onPhoto} />
          </div>
        </form>
      </section>

      <section className="record" aria-live="polite">
        <p className="kicker">Against the official record</p>
        {!result && !error && (
          <div className="record-empty">
            <p>The answer appears here, with the official circular beside it.</p>
            <p className="quiet">
              The checker never calls a notice fake on its own. Only the university's own warnings do that.
            </p>
          </div>
        )}
        {error && <p className="error-line">{error}</p>}
        {result && <Answer result={result} labels={labels} />}
      </section>
    </div>
  )
}

function Answer({ result, labels }: { result: CheckResult; labels: Labels }) {
  const tone = TONE[result.verdict]
  return (
    <div className="answer">
      <div className={`stamp big tone-${tone} thunk`} role="status">
        {labels.verdicts[result.verdict]}
      </div>
      <p className="answer-msg">{result.message}</p>

      {result.diffs.length > 0 && (
        <table className="diff">
          <thead>
            <tr>
              <th scope="col" />
              <th scope="col">Forward says</th>
              <th scope="col">Official says</th>
            </tr>
          </thead>
          <tbody>
            {result.diffs.map((d) => (
              <tr key={d.field}>
                <th scope="row">{d.field}</th>
                <td className="mono">
                  <s>{d.forward ?? '—'}</s>
                </td>
                <td className="mono official">{d.official ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {result.official && (
        <p className="source-line">
          Official: <span className="mono">{result.official.number ?? 'notice'}</span> of{' '}
          {formatDate(result.official.issued_on)}
          {result.official.source_url && (
            <>
              {' · '}
              <a href={result.official.source_url} target="_blank" rel="noreferrer">
                open the PDF
              </a>
            </>
          )}
        </p>
      )}
      {result.latest && result.latest.key !== result.official?.key && (
        <p className="source-line">
          Newer: <span className="mono">{result.latest.number ?? 'notice'}</span> of{' '}
          {formatDate(result.latest.issued_on)}
          {result.latest.source_url && (
            <>
              {' · '}
              <a href={result.latest.source_url} target="_blank" rel="noreferrer">
                open the PDF
              </a>
            </>
          )}
        </p>
      )}
      {result.candidates.length > 0 && (
        <div className="near">
          <p className="quiet">Closest circulars on file:</p>
          <ul>
            {result.candidates.map((c) => (
              <li key={c.key}>
                <span className="mono">{c.number ?? 'notice'}</span> · {formatDate(c.issued_on)} · {c.subject}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
