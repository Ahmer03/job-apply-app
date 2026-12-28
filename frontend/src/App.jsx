import { useEffect, useState } from 'react'
import { Loader2, WifiOff } from 'lucide-react'
import { getApplications, getHealth, getProfile } from './api'
import Navbar from './components/Navbar'
import HistoryPage from './pages/HistoryPage'
import NewApplicationPage from './pages/NewApplicationPage'
import ProfilePage from './pages/ProfilePage'

export default function App() {
  const [activeTab, setActiveTab] = useState('profile')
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
    <div className="min-h-screen bg-slate-50 text-slate-800 transition-colors duration-200 dark:bg-slate-950 dark:text-slate-100">
      <Navbar
        activeTab={activeTab}
        onChangeTab={setActiveTab}
        darkMode={darkMode}
        onToggleDark={() => setDarkMode((prev) => !prev)}
        aiStatus={aiStatus}
        applicationCount={applications.length}
      />

      <main className="mx-auto max-w-6xl px-4 py-6 sm:px-6 sm:py-8">
        {loading ? (
          <div className="flex flex-col items-center justify-center py-24 text-slate-500 dark:text-slate-400">
            <Loader2 className="h-6 w-6 animate-spin text-brand-600 dark:text-brand-400" />
            <p className="mt-3 text-sm">Loading your profile and applications...</p>
          </div>
        ) : loadError ? (
          <div className="card mx-auto max-w-lg p-8 text-center">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-rose-50 text-rose-500 dark:bg-rose-950/50 dark:text-rose-400">
              <WifiOff className="h-6 w-6" />
            </div>
            <h2 className="mt-4 text-lg font-semibold text-slate-900 dark:text-white">
              Backend Not Reachable
            </h2>
            <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">{loadError}</p>
            <p className="mt-3 text-xs text-slate-400">
              Start the FastAPI server with{' '}
              <code className="rounded bg-slate-100 px-1.5 py-0.5 dark:bg-slate-800">
                uvicorn main:app --reload
              </code>{' '}
              inside <code className="rounded bg-slate-100 px-1.5 py-0.5 dark:bg-slate-800">backend/</code>.
            </p>
            <button type="button" onClick={loadAll} className="btn-primary mt-5">
              Retry Connection
            </button>
          </div>
        ) : (
          <>
            {activeTab === 'profile' && (
              <ProfilePage
                profile={profile}
                onProfileSaved={setProfile}
                onGoToApply={() => setActiveTab('apply')}
              />
            )}
            {activeTab === 'apply' && (
              <NewApplicationPage
                profile={profile}
                aiStatus={aiStatus}
                emailStatus={emailStatus}
                onProfileSaved={setProfile}
                onApplicationSaved={(record) =>
                  setApplications((prev) => [record, ...prev])
                }
                onGoToHistory={() => setActiveTab('history')}
                onGoToProfile={() => setActiveTab('profile')}
              />
            )}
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
