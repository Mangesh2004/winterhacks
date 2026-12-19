import { lazy, Suspense, useState } from 'react'
import { formatDate, getMap, type Cohort, type CohortMap, type Options, type RegisterEntry } from './api'
import { MapView } from './MapView'

// cytoscape is large; load the graph only when it is opened.
const GraphView = lazy(() => import('./GraphView').then((m) => ({ default: m.GraphView })))

const SAVED = 'notice-map:cohort'
const BLANK: Cohort = { programme: '', branch: '', pattern: '', semester: '' }

function savedCohort(): Cohort {
  try {
    return { ...BLANK, ...JSON.parse(localStorage.getItem(SAVED) ?? '{}') }
  } catch {
    return BLANK
  }
}

export function CourseView({ options, register }: { options: Options; register: RegisterEntry[] }) {
  const [cohort, setCohort] = useState<Cohort>(savedCohort)
  const [asOf, setAsOf] = useState('')
  const [map, setMap] = useState<CohortMap | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [showGraph, setShowGraph] = useState(false)

  const set = (k: keyof Cohort) => (e: React.ChangeEvent<HTMLInputElement>) =>
    setCohort({ ...cohort, [k]: e.target.value })

  async function load(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      setMap(await getMap(cohort, asOf || undefined))
      localStorage.setItem(SAVED, JSON.stringify(cohort))
    } catch (err) {
      setError((err as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="course">
      <aside className="slip">
        <h2 className="slip-title">Your course</h2>
        <p className="slip-note">
          Suggestions list the courses named in circulars on file. University-wide circulars apply to
          every course.
        </p>
        <form onSubmit={load} className="fields">
          <Field label="Programme" hint="as on hall ticket">
            <input
              required
              value={cohort.programme}
              onChange={set('programme')}
              list="programmes"
              autoComplete="off"
            />
            <datalist id="programmes">
              {options.programmes.map((p) => (
                <option key={p} value={p} />
              ))}
            </datalist>
          </Field>
          <Field label="Branch" hint="optional">
            <input value={cohort.branch} onChange={set('branch')} list="branches" autoComplete="off" />
            <datalist id="branches">
              {options.branches.map((b) => (
                <option key={b} value={b} />
              ))}
            </datalist>
          </Field>
          <div className="pair">
            <Field label="Pattern" hint="year">
              <input
                value={cohort.pattern}
                onChange={set('pattern')}
                list="patterns"
                inputMode="numeric"
                pattern="\d{4}"
                autoComplete="off"
              />
              <datalist id="patterns">
                {options.patterns.map((p) => (
                  <option key={p} value={p} />
                ))}
              </datalist>
            </Field>
            <Field label="Semester">
              <input
                value={cohort.semester}
                onChange={set('semester')}
                type="number"
                min={1}
                inputMode="numeric"
              />
            </Field>
          </div>
          <Field label="As of" hint="blank means today">
            <input type="date" value={asOf} onChange={(e) => setAsOf(e.target.value)} />
          </Field>
          <button className="press" disabled={busy}>
            {busy ? 'Reading circulars…' : 'Show my map'}
          </button>
        </form>
        {error && <p className="error-line">{error}</p>}
      </aside>

      <section className="results">
        {!map && <Latest register={register} />}
        {map && (
          <>
            <header className="results-head">
              <div>
                <p className="kicker">Map for</p>
                <h2>{map.cohort}</h2>
              </div>
              <p className="asof">
                as of <span className="mono">{formatDate(map.today)}</span>
              </p>
            </header>
            <MapView map={map} labels={options.labels} />
            {map.graph.nodes.length > 0 && (
              <div className="graph-block">
                <button type="button" className="ghost" onClick={() => setShowGraph(!showGraph)}>
                  {showGraph ? 'Hide' : 'Show'} how these circulars connect
                </button>
                {showGraph && (
                  <Suspense fallback={<p className="quiet">Drawing the graph…</p>}>
                    <GraphView data={map.graph} />
                  </Suspense>
                )}
              </div>
            )}
          </>
        )}
      </section>
    </div>
  )
}

function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <label className="field">
      <span className="field-label">
        {label}
        {hint && <i>{hint}</i>}
      </span>
      {children}
    </label>
  )
}

function Latest({ register }: { register: RegisterEntry[] }) {
  const latest = register.slice(0, 4)
  return (
    <div className="latest">
      <p className="kicker">Latest on file</p>
      <h2 className="latest-title">Fill in your course to see what these change for you.</h2>
      <ol className="latest-list">
        {latest.map((c, i) => (
          <li key={c.key} style={{ '--i': i } as React.CSSProperties}>
            <span className="mono latest-no">{c.number ?? 'Notice'}</span>
            <span className="latest-date">{formatDate(c.issued_on)}</span>
            <span className="latest-subject">{c.subject}</span>
          </li>
        ))}
      </ol>
    </div>
  )
}
