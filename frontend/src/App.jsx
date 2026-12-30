import { useEffect, useState } from 'react'
import { getApplications, getHealth, getProfile } from './api'
import Navbar from './components/Navbar'
import HistoryPage from './pages/HistoryPage'
import NewApplicationPage from './pages/NewApplicationPage'
import ProfilePage from './pages/ProfilePage'

export default function App() {
  const [activeTab, setActiveTab] = useState('apply')
  const [darkMode, setDarkMode] = useState(() => {
    try {
      const saved = localStorage.getItem('applycraft-theme')
      if (saved) return saved === 'dark'
      return window.matchMedia?.('(prefers-color-scheme: dark)').matches || false
    } catch {
      return false
    }
  })

  const [profile, setProfile] = useState(null)
  const [applications, setApplications] = useState([])
  const [aiStatus, setAiStatus] = useState(null)
  const [emailStatus, setEmailStatus] = useState(null)
  const [applyKey, setApplyKey] = useState(0) // changing this starts a blank application
  const [sentNotice, setSentNotice] = useState(null) // { to, warning } after an email is sent
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')

  useEffect(() => {
    const root = document.documentElement
    if (darkMode) root.classList.add('dark')
    else root.classList.remove('dark')
    try {
      localStorage.setItem('applycraft-theme', darkMode ? 'dark' : 'light')
    } catch {
      // ignore storage errors
    }
  }, [darkMode])

  const loadAll = async () => {
    setLoading(true)
    setLoadError('')
    try {
      const [health, prof, apps] = await Promise.all([
        getHealth(),
        getProfile(),
        getApplications(),
      ])
      setAiStatus(health?.ai || null)
      setEmailStatus(health?.email || null)
      setProfile(prof)
      if (!prof?.name) setActiveTab('profile') // nothing to tailor yet
      setApplications(Array.isArray(apps) ? apps : [])
    } catch (err) {
      setLoadError(
        err.message || 'Unable to connect to the FastAPI backend on http://127.0.0.1:8000.'
      )
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadAll()
  }, [])

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[14rem_minmax(0,1fr)]">
      <Navbar
        activeTab={activeTab}
        onChangeTab={(tab) => {
          setActiveTab(tab)
          window.scrollTo({ top: 0 })
        }}
        darkMode={darkMode}
        onToggleDark={() => setDarkMode((prev) => !prev)}
        aiStatus={aiStatus}
        emailStatus={emailStatus}
        applicationCount={applications.length}
      />

      <main className="w-full max-w-[88rem] px-5 py-8 lg:px-10 lg:py-10">
        {loading ? (
          <p role="status" className="text-muted">
            Loading…
          </p>
        ) : loadError ? (
          <div className="max-w-xl">
            <h1 className="text-[1.75rem] leading-tight">Your data could not be loaded</h1>
            <p className="mt-3">{loadError}</p>
            <p className="mt-3 text-muted">
              If the backend is not running, start it from the <code>backend</code> folder with{' '}
              <code className="rounded-sm bg-canvas px-1.5 py-0.5 text-sm">uvicorn main:app --reload</code>
            </p>
            <button type="button" onClick={loadAll} className="btn btn-primary mt-6">
              Try again
            </button>
          </div>
        ) : (
          <>
            {/* Kept mounted while hidden, so switching tabs never discards unsaved work */}
            <div hidden={activeTab !== 'profile'}>
              <ProfilePage
                profile={profile}
                onProfileSaved={setProfile}
              />
            </div>
            <div hidden={activeTab !== 'apply'}>
              <NewApplicationPage
                key={applyKey}
                profile={profile}
                emailStatus={emailStatus}
                onProfileSaved={setProfile}
                onApplicationSaved={(record) =>
                  setApplications((prev) => [record, ...prev.filter((item) => item.id !== record.id)])
                }
                onGoToHistory={() => setActiveTab('history')}
                onGoToProfile={() => setActiveTab('profile')}
                onStartNew={() => setApplyKey((key) => key + 1)}
                sentNotice={sentNotice}
                onDismissSentNotice={() => setSentNotice(null)}
                onSent={(record, warning) => {
                  setSentNotice({ to: record.hr_email, warning })
                  setApplyKey((key) => key + 1)
                  window.scrollTo({ top: 0 })
                }}
              />
            </div>
            {activeTab === 'history' && (
              <HistoryPage
                applications={applications}
                onApplicationsChange={setApplications}
                onGoToApply={() => setActiveTab('apply')}
              />
            )}
          </>
        )}
      </main>
    </div>
  )
}
