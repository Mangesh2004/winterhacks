import { lazy, Suspense, useEffect, useState } from 'react'
import { getMap, getOptions, type Cohort, type CohortMap, type Options } from './api'
import { ForwardCheck } from './ForwardCheck'
import { MapView } from './MapView'
import './App.css'

// cytoscape is large; load the graph view only when it is opened.
const GraphView = lazy(() => import('./GraphView').then((m) => ({ default: m.GraphView })))

const START: Cohort = { programme: 'B.E.', branch: 'Computer Engineering', pattern: '2019', semester: '7' }

export default function App() {
  const [options, setOptions] = useState<Options | null>(null)
  const [cohort, setCohort] = useState<Cohort>(START)
  const [today, setToday] = useState('')
  const [map, setMap] = useState<CohortMap | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [showGraph, setShowGraph] = useState(false)

  useEffect(() => {
    getOptions().then(setOptions).catch((e: Error) => setError(e.message))
  }, [])

  async function load(e?: React.FormEvent) {
    e?.preventDefault()
    setError(null)
    try {
      setMap(await getMap(cohort, today || undefined))
    } catch (err) {
      setError((err as Error).message)
    }
  }

  const set = (k: keyof Cohort) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setCohort({ ...cohort, [k]: e.target.value })

  return (
    <main>
      <header>
        <h1>Notice Map</h1>
        <p className="tagline">What SPPU's official circulars change for your course, with sources.</p>
        <p className="disclaimer">Unofficial student project. Not affiliated with Savitribai Phule Pune University. Always confirm with your college.</p>
      </header>

      <form className="card grid" onSubmit={load}>
        <label>Programme
          <select value={cohort.programme} onChange={set('programme')}>
            {(options?.programmes ?? [START.programme]).map((p) => <option key={p}>{p}</option>)}
          </select>
        </label>
        <label>Branch<input value={cohort.branch} onChange={set('branch')} placeholder="optional" /></label>
        <label>Pattern
          <select value={cohort.pattern} onChange={set('pattern')}>
            {(options?.patterns ?? ['2019', '2024']).map((p) => <option key={p}>{p}</option>)}
          </select>
        </label>
        <label>Semester
          <select value={cohort.semester} onChange={set('semester')}>
            {(options?.semesters ?? [7]).map((s) => <option key={s}>{s}</option>)}
          </select>
        </label>
        <label>As of date<input type="date" value={today} onChange={(e) => setToday(e.target.value)} /></label>
        <button>Show my map</button>
      </form>

      {error && <p className="warn-text">{error}</p>}

      {map && (
        <>
          <div className="row">
            <h2>{map.cohort} <span className="muted">as of {map.today}</span></h2>
            <button className="link" onClick={() => setShowGraph(!showGraph)}>{showGraph ? 'Hide' : 'Show'} graph</button>
          </div>
          {map.data_source === 'answer-key' && (
            <p className="muted">Showing the hand-checked sample of real circulars (live extraction not connected yet).</p>
          )}
          {showGraph && (
            <Suspense fallback={<p className="muted">Loading graph…</p>}>
              <GraphView data={map.graph} />
            </Suspense>
          )}
          <MapView map={map} />
        </>
      )}

      <ForwardCheck />

      <footer className="muted">"Not on the official list" never means fake: a notice may be new or college-level.</footer>
    </main>
  )
}
