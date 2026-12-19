import { useEffect, useState } from 'react'
import { formatDate, getOptions, getRegister, type Options, type RegisterEntry } from './api'
import { CourseView } from './CourseView'
import { ForwardCheck } from './ForwardCheck'
import { RegisterView } from './RegisterView'
import './App.css'

type Tab = 'course' | 'check' | 'register'
const TABS: { id: Tab; title: string; hint: string }[] = [
  { id: 'course', title: 'My course', hint: 'What changed for you' },
  { id: 'check', title: 'Check a forward', hint: 'Is that WhatsApp circular real?' },
  { id: 'register', title: 'The register', hint: 'Every circular on file' },
]

function tabFromHash(): Tab {
  const h = window.location.hash.replace('#', '')
  return (TABS.find((t) => t.id === h)?.id ?? 'course') as Tab
}

export default function App() {
  const [tab, setTab] = useState<Tab>(tabFromHash)
  const [options, setOptions] = useState<Options | null>(null)
  const [register, setRegister] = useState<RegisterEntry[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    Promise.all([getOptions(), getRegister()])
      .then(([o, r]) => {
        setOptions(o)
        setRegister(r.circulars)
      })
      .catch((e: Error) => setError(e.message))
    const onHash = () => setTab(tabFromHash())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  const newest = register?.find((c) => c.issued_on)

  return (
    <div className="desk">
      <header className="masthead">
        <div>
          <p className="kicker">Unofficial · for students of Savitribai Phule Pune University</p>
          <h1>
            Notice <span>Map</span>
          </h1>
          <p className="lede">
            What the university's circulars change for your course. Every line points back to the
            official PDF it came from.
          </p>
        </div>
        <div className="stamp mast-stamp" aria-label="Unofficial, not issued by the university">
          Unofficial
          <small>not issued by SPPU</small>
        </div>
      </header>

      <p className="ticker" aria-live="polite">
        {error && <span className="ticker-error">Could not reach the register: {error}</span>}
        {!error && !register && <span>Opening the register…</span>}
        {register && options && (
          <>
            <span>
              <b>{register.length}</b> circulars on file
            </span>
            {newest && (
              <span>
                newest <b className="mono">{newest.number ?? 'notice'}</b> of {formatDate(newest.issued_on)}
              </span>
            )}
            <span className={`source-tag ${options.data_source}`}>
              {options.labels.data_sources[options.data_source] ?? options.data_source}
            </span>
          </>
        )}
      </p>

      <nav className="tabs" role="tablist" aria-label="Sections">
        {TABS.map((t) => (
          <a
            key={t.id}
            href={`#${t.id}`}
            role="tab"
            aria-selected={tab === t.id}
            className={tab === t.id ? 'tab on' : 'tab'}
          >
            <span className="tab-title">
              {t.title}
              {t.id === 'register' && register ? <em>{register.length}</em> : null}
            </span>
            <span className="tab-hint">{t.hint}</span>
          </a>
        ))}
      </nav>

      <main className="sheet" key={tab}>
        {options && register ? (
          <>
            {tab === 'course' && <CourseView options={options} register={register} />}
            {tab === 'check' && <ForwardCheck labels={options.labels} />}
            {tab === 'register' && <RegisterView register={register} labels={options.labels} />}
          </>
        ) : (
          <div className="loading-sheet">{error ? 'The register is unavailable right now.' : 'Loading…'}</div>
        )}
      </main>

      <footer className="colophon">
        <p>
          Built by a student, not by the university. "Not on the official list" never means fake: a
          notice can be new, or from your college. When in doubt, ask your college office.
        </p>
      </footer>
    </div>
  )
}
