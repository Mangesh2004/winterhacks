import { formatDate, type CohortMap, type Fact, type MapItem } from './api'

const TOPIC: Record<string, string> = {
  exam_schedule: 'Exam dates',
  exam_form: 'Exam forms & applications',
  result: 'Results',
  revaluation: 'Revaluation',
  hall_ticket: 'Hall tickets',
  admission: 'Admissions',
  holiday: 'Holidays',
  other: 'Other notices',
}

const STATUS: Record<MapItem['status'], string> = {
  upcoming: 'Upcoming',
  past: 'Past',
  open: 'Open',
  closed: 'Closed',
  conflict: 'Circulars disagree',
  cancelled: 'Cancelled, new date awaited',
  no_date: 'No date given',
}

function Source({ f }: { f: Fact }) {
  const label = f.circular.number ? `Circular ${f.circular.number}` : 'Notice'
  return (
    <span className="source">
      {f.circular.source_url ? (
        <a href={f.circular.source_url} target="_blank" rel="noreferrer">
          {label}
        </a>
      ) : (
        label
      )}{' '}
      · {formatDate(f.circular.issued_on)}
    </span>
  )
}

function FactLine({ f }: { f: Fact }) {
  return (
    <div className="fact">
      <div>
        <strong>{f.type}</strong>
        {f.old_date && <> · was {formatDate(f.old_date)}</>}
        {f.new_date && <> · now <strong>{formatDate(f.new_date)}</strong></>}
        {f.confidence < 0.8 && <span className="chip warn">low confidence</span>}
      </div>
      <div className="desc">{f.description}</div>
      <Source f={f} />
    </div>
  )
}

export function MapView({ map }: { map: CohortMap }) {
  return (
    <section>
      {map.fake_warnings.map((w) => (
        <div className="banner" key={w.fact_id}>
          <strong>SPPU warning:</strong> {w.description} <Source f={w} />
        </div>
      ))}

      {map.plan && map.plan.accepted.length > 0 && (
        <div className="card plan">
          <h3>What to do</h3>
          <ul>
            {map.plan.accepted.map((a) => (
              <li key={a.text}>{a.text}</li>
            ))}
          </ul>
          {map.plan.rejected.length > 0 && (
            <p className="muted">{map.plan.rejected.length} suggestion(s) hidden: could not be verified against the circulars.</p>
          )}
        </div>
      )}

      {map.items.length === 0 && <p className="muted">No circulars found for this course yet.</p>}

      {map.items.map((item, i) => (
        <div className="card" key={`${item.topic}-${i}`}>
          <div className="card-head">
            <h3>{TOPIC[item.topic] ?? item.topic}</h3>
            <span className={`chip ${item.status}`}>{STATUS[item.status]}</span>
          </div>
          {item.conflicts.length > 0 && (
            <p className="warn-text">These circulars disagree. Confirm with your college before acting.</p>
          )}
          {[...item.current, ...item.conflicts].map((f) => (
            <FactLine f={f} key={f.fact_id} />
          ))}
          {item.history.length > 0 && (
            <details>
              <summary>Earlier circulars ({item.history.length}), now replaced</summary>
              {item.history.map((f) => (
                <FactLine f={f} key={f.fact_id} />
              ))}
            </details>
          )}
        </div>
      ))}
    </section>
  )
}
