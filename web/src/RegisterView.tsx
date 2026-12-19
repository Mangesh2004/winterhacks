import { useMemo, useState } from 'react'
import { formatDate, type Labels, type RegisterEntry } from './api'

export function RegisterView({ register, labels }: { register: RegisterEntry[]; labels: Labels }) {
  const [q, setQ] = useState('')
  const [topic, setTopic] = useState('')

  const topics = useMemo(() => [...new Set(register.flatMap((c) => c.topics))].sort(), [register])
  const rows = useMemo(() => {
    const needle = q.trim().toLowerCase()
    return register.filter(
      (c) =>
        (!topic || c.topics.includes(topic)) &&
        (!needle || `${c.number ?? ''} ${c.subject} ${c.programmes.join(' ')}`.toLowerCase().includes(needle)),
    )
  }, [register, q, topic])

  return (
    <div className="register">
      <header className="register-head">
        <div>
          <p className="kicker">The register</p>
          <h2>Every circular on file, newest first</h2>
        </div>
        <div className="register-tools">
          <input
            type="search"
            placeholder="Search number, subject or course"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            aria-label="Search the register"
          />
          <div className="chips" role="group" aria-label="Filter by topic">
            <button type="button" className={topic === '' ? 'chip on' : 'chip'} onClick={() => setTopic('')}>
              All
            </button>
            {topics.map((t) => (
              <button
                type="button"
                key={t}
                className={topic === t ? 'chip on' : 'chip'}
                onClick={() => setTopic(t)}
              >
                {labels.topics[t] ?? t}
              </button>
            ))}
          </div>
        </div>
      </header>

      <ol className="ledger">
        {rows.map((c, i) => (
          <li key={c.key} className="ledger-row" style={{ '--i': Math.min(i, 12) } as React.CSSProperties}>
            <span className="ledger-no mono">{c.number ?? '—'}</span>
            <span className="ledger-date">{formatDate(c.issued_on)}</span>
            <div className="ledger-body">
              <p className="ledger-subject">{c.subject}</p>
              <p className="ledger-meta">
                <span className="ledger-for">
                  {c.event_types.length === 0
                    ? 'No student action'
                    : c.applies_to_all
                      ? 'All courses'
                      : c.programmes.join(', ')}
                </span>
                {c.event_types.includes('fake_warning') && <span className="tag tone-red">fake-circular warning</span>}
                {c.topics.map((t) => (
                  <span className="tag" key={t}>
                    {labels.topics[t] ?? t}
                  </span>
                ))}
                {c.cites.length > 0 && <span className="cites">cites {c.cites.join(', ')}</span>}
              </p>
            </div>
            {c.source_url ? (
              <a className="ledger-pdf" href={c.source_url} target="_blank" rel="noreferrer">
                PDF ↗
              </a>
            ) : (
              <span className="ledger-pdf quiet">—</span>
            )}
          </li>
        ))}
        {rows.length === 0 && <li className="empty">Nothing in the register matches.</li>}
      </ol>
    </div>
  )
}
