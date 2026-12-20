import { dateParts, formatDate, type CohortMap, type Fact, type Labels, type MapItem, type Status } from './api'

const TONE: Record<Status, string> = {
  upcoming: 'green',
  open: 'green',
  past: 'faint',
  closed: 'faint',
  conflict: 'red',
  cancelled: 'red',
  no_date: 'amber',
}

function SourceLine({ f, lead = 'From' }: { f: Fact; lead?: string }) {
  const name = f.circular.number ? `circular ${f.circular.number}` : 'an unnumbered notice'
  return (
    <p className="source-line">
      {lead} <span className="mono">{name}</span>, issued {formatDate(f.circular.issued_on)}
      {f.circular.source_url && (
        <>
          {' · '}
          <a href={f.circular.source_url} target="_blank" rel="noreferrer">
            open the PDF
          </a>
        </>
      )}
    </p>
  )
}

function Leaf({ iso, struck }: { iso: string; struck?: boolean }) {
  const p = dateParts(iso)
  return (
    <div className={struck ? 'leaf struck' : 'leaf'} aria-label={formatDate(iso)}>
      <span className="leaf-month">{p.month}</span>
      <span className="leaf-day">{p.day}</span>
      <span className="leaf-year">{p.weekday.slice(0, 3)} · {p.year}</span>
    </div>
  )
}

function FactRow({ f, labels }: { f: Fact; labels: Labels }) {
  const kind = labels.event_types[f.type] ?? f.type
  return (
    <div className="fact">
      {f.new_date ? <Leaf iso={f.new_date} /> : <div className="leaf blank">no date</div>}
      <div className="fact-text">
        <p className="fact-kind">
          {kind}
          {f.old_date && (
            <>
              {' · was '}
              <s className="mono">{formatDate(f.old_date)}</s>
            </>
          )}
          {f.confidence < 0.8 && <span className="flag">read with low confidence</span>}
        </p>
        <p className="fact-desc">{f.description}</p>
        {f.quote && (
          <blockquote className="quote" lang="mr">
            {f.quote}
          </blockquote>
        )}
        <SourceLine f={f} />
      </div>
    </div>
  )
}

/** How a date moved, oldest circular first, ending with the one in force. */
function Trail({ item, labels }: { item: MapItem; labels: Labels }) {
  const steps = [...item.history].sort((a, b) =>
    (a.circular.issued_on ?? '').localeCompare(b.circular.issued_on ?? ''),
  )
  if (steps.length === 0) return null
  const now = item.current[0]
  return (
    <details className="trail">
      <summary>
        How this changed <span className="mono">({steps.length + (now ? 1 : 0)} circulars)</span>
      </summary>
      <ol>
        {steps.map((f) => (
          <li key={f.fact_id}>
            <span className="mono trail-no">{f.circular.number ?? 'notice'}</span>
            <span className="trail-when">{formatDate(f.circular.issued_on)}</span>
            <span className="trail-what">
              {labels.event_types[f.type] ?? f.type}
              {f.old_date && <> <s>{formatDate(f.old_date)}</s></>}
              {f.new_date && <> → {formatDate(f.new_date)}</>}
            </span>
            {f.replaced_by?.number && <span className="trail-by">replaced by {f.replaced_by.number}</span>}
          </li>
        ))}
        {now && (
          <li className="trail-now">
            <span className="mono trail-no">{now.circular.number ?? 'notice'}</span>
            <span className="trail-when">{formatDate(now.circular.issued_on)}</span>
            <span className="trail-what">
              {labels.event_types[now.type] ?? now.type}
              {now.old_date && <> <s>{formatDate(now.old_date)}</s></>}
              {now.new_date && <> → <b>{formatDate(now.new_date)}</b></>}
            </span>
            <span className="trail-by in-force">in force</span>
          </li>
        )}
      </ol>
    </details>
  )
}

// Most pressing first: disagreements, then what is still ahead, then the rest.
const ORDER: Record<Status, number> = {
  conflict: 0,
  upcoming: 1,
  open: 1,
  cancelled: 2,
  no_date: 3,
  past: 4,
  closed: 4,
}

function Entry({ item, labels, i }: { item: MapItem; labels: Labels; i: number }) {
  return (
    <article className={`entry tone-${TONE[item.status]}`} style={{ '--i': i } as React.CSSProperties}>
      <header className="entry-head">
        <h3>{labels.topics[item.topic] ?? item.topic}</h3>
        <span className={`stamp small tone-${TONE[item.status]}`}>{labels.statuses[item.status]}</span>
      </header>
      {item.conflicts.length > 0 && (
        <p className="disagree">These circulars say different things. Ask your college before you act.</p>
      )}
      <div className={item.conflicts.length ? 'facts split' : 'facts'}>
        {[...item.current, ...item.conflicts].map((f) => (
          <FactRow f={f} labels={labels} key={f.fact_id} />
        ))}
      </div>
      <Trail item={item} labels={labels} />
    </article>
  )
}

export function MapView({ map, labels }: { map: CohortMap; labels: Labels }) {
  const ranked = [...map.items].sort((a, b) => ORDER[a.status] - ORDER[b.status])
  const main = ranked.filter((i) => i.topic !== 'other')
  const rest = ranked.filter((i) => i.topic === 'other')
  return (
    <div className="map">
      {map.fake_warnings.map((w) => (
        <aside className="alarm" key={w.fact_id}>
          <span className="stamp tone-red alarm-stamp">Warning</span>
          <div>
            <p className="alarm-title">The university has warned about a fake circular</p>
            <p>{w.description}</p>
            <SourceLine f={w} lead="Warning in" />
          </div>
        </aside>
      ))}

      {map.plan && map.plan.accepted.length > 0 && (
        <section className="todo">
          <h3>What to do</h3>
          <ul>
            {map.plan.accepted.map((a) => (
              <li key={a.text}>{a.text}</li>
            ))}
          </ul>
          {map.plan.rejected.length > 0 && (
            <p className="quiet">
              {map.plan.rejected.length} suggestion(s) hidden because they could not be matched to a circular.
            </p>
          )}
        </section>
      )}

      {map.items.length === 0 && (
        <div className="empty">
          <p>No circular on file changes anything for this course on this date.</p>
          <p className="quiet">Check the spelling of the programme, or try another date.</p>
        </div>
      )}

      {main.map((item, i) => (
        <Entry item={item} labels={labels} i={i} key={`${item.topic}-${item.session}-${i}`} />
      ))}

      {rest.length > 0 && (
        <details className="more">
          <summary>
            {labels.topics.other ?? 'Other notices'} <span className="mono">({rest.length})</span>
            <span className="quiet"> · mostly letters to colleges</span>
          </summary>
          {rest.map((item, i) => (
            <Entry item={item} labels={labels} i={i} key={`other-${item.session}-${i}`} />
          ))}
        </details>
      )}
    </div>
  )
}
