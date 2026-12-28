import { useMemo, useState } from 'react'
import { ExternalLink, FileText, Mail, Search, Trash2, X } from 'lucide-react'
import { deleteApplication, getPdfUrl, updateApplicationStatus } from '../api'

const STATUS_OPTIONS = ['Applied', 'Interview', 'Rejected']

const STATUS_STYLES = {
  Applied:
    'border-sky-200 bg-sky-50 text-sky-700 dark:border-sky-800/60 dark:bg-sky-950/50 dark:text-sky-300',
  Interview:
    'border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/60 dark:bg-emerald-950/50 dark:text-emerald-300',
  Rejected:
    'border-rose-200 bg-rose-50 text-rose-700 dark:border-rose-800/60 dark:bg-rose-950/50 dark:text-rose-300',
}

export default function HistoryPage({ applications, onApplicationsChange, onGoToApply }) {
  const [query, setQuery] = useState('')
  const [statusFilter, setStatusFilter] = useState('All')
  const [updatingId, setUpdatingId] = useState('')
  const [selectedApp, setSelectedApp] = useState(null)
  const [error, setError] = useState('')

  const counts = useMemo(() => {
    return applications.reduce(
      (acc, app) => {
        acc.All += 1
        if (acc[app.status] !== undefined) acc[app.status] += 1
        return acc
      },
      { All: 0, Applied: 0, Interview: 0, Rejected: 0 }
    )
  }, [applications])

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    return applications.filter((app) => {
      const matchesStatus = statusFilter === 'All' || app.status === statusFilter
      const matchesQuery =
        !q ||
        app.company?.toLowerCase().includes(q) ||
        app.role?.toLowerCase().includes(q) ||
        app.date?.toLowerCase().includes(q)
      return matchesStatus && matchesQuery
    })
  }, [applications, query, statusFilter])

  const handleStatusChange = async (id, nextStatus) => {
    setError('')
    setUpdatingId(id)
    try {
      const updated = await updateApplicationStatus(id, nextStatus)
      onApplicationsChange(applications.map((item) => (item.id === id ? updated : item)))
    } catch (err) {
      setError(err.message || 'Could not update application status.')
    } finally {
      setUpdatingId('')
    }
  }

  const handleDelete = async (id, company) => {
    if (!window.confirm(`Delete application for ${company}? This also removes its saved PDF.`)) {
      return
    }
    setError('')
    try {
      await deleteApplication(id)
      onApplicationsChange(applications.filter((item) => item.id !== id))
      if (selectedApp?.id === id) setSelectedApp(null)
    } catch (err) {
      setError(err.message || 'Could not delete application.')
    }
  }

  return (
    <div className="space-y-5">
      {/* Header & stats */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {['All', ...STATUS_OPTIONS].map((key) => {
          const active = statusFilter === key
          return (
            <button
              key={key}
              type="button"
              onClick={() => setStatusFilter(key)}
              className={`card p-4 text-left transition ${
                active
                  ? 'ring-2 ring-brand-500/40 dark:ring-brand-400/40'
                  : 'hover:border-slate-300 dark:hover:border-slate-700'
              }`}
            >
              <div className="text-xs font-medium uppercase tracking-wide text-slate-500 dark:text-slate-400">
                {key === 'All' ? 'Total' : key}
              </div>
              <div className="mt-1 text-2xl font-bold text-slate-900 dark:text-white">
                {counts[key]}
              </div>
            </button>
          )
        })}
      </div>

      {/* Main table card */}
      <div className="card overflow-hidden">
        <div className="flex flex-col gap-3 border-b border-slate-100 px-5 py-4 sm:flex-row sm:items-center sm:justify-between dark:border-slate-800">
          <div>
            <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
              Application History
            </h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Stored locally in <code className="text-[11px]">data/applications.json</code> and{' '}
              <code className="text-[11px]">outputs/</code>.
            </p>
          </div>
          <div className="relative w-full sm:w-64">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search company or role..."
              className="input py-2 pl-9"
            />
          </div>
        </div>

        {error && (
          <div className="mx-5 mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-700 dark:border-rose-800/50 dark:bg-rose-950/40 dark:text-rose-300">
            {error}
          </div>
        )}

        {filtered.length === 0 ? (
          <div className="px-6 py-14 text-center">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-slate-400 dark:bg-slate-800">
              <FileText className="h-6 w-6" />
            </div>
            <h3 className="mt-3 text-sm font-semibold text-slate-800 dark:text-slate-100">
              {applications.length === 0 ? 'No saved applications yet' : 'No matching applications'}
            </h3>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              {applications.length === 0
                ? 'Generate your first tailored CV and email to start tracking your progress.'
                : 'Try adjusting your search query or status filter.'}
            </p>
            {applications.length === 0 && (
              <button type="button" onClick={onGoToApply} className="btn-primary mt-5">
                Start New Application
              </button>
            )}
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[680px] text-left text-sm">
              <thead>
                <tr className="border-b border-slate-100 bg-slate-50/70 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:border-slate-800 dark:bg-slate-800/40 dark:text-slate-400">
                  <th className="px-5 py-3">Company</th>
                  <th className="px-5 py-3">Role</th>
                  <th className="px-5 py-3">Date</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3">CV PDF</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {filtered.map((app) => (
                  <tr
                    key={app.id}
                    className="transition hover:bg-slate-50/70 dark:hover:bg-slate-800/30"
                  >
                    <td className="px-5 py-3.5 font-medium text-slate-900 dark:text-white">
                      {app.company}
                    </td>
                    <td className="px-5 py-3.5 text-slate-600 dark:text-slate-300">{app.role}</td>
                    <td className="px-5 py-3.5 text-slate-500 dark:text-slate-400">{app.date}</td>
                    <td className="px-5 py-3.5">
                      <div className="flex items-center gap-2">
                        <select
                          value={app.status}
                          disabled={updatingId === app.id}
                          onChange={(e) => handleStatusChange(app.id, e.target.value)}
                          className={`rounded-full border px-3 py-1 text-xs font-medium focus:outline-none focus:ring-2 focus:ring-brand-500/30 ${
                            STATUS_STYLES[app.status] || STATUS_STYLES.Applied
                          }`}
                        >
                          {STATUS_OPTIONS.map((opt) => (
                            <option key={opt} value={opt} className="bg-white text-slate-800 dark:bg-slate-800 dark:text-slate-100">
                              {opt}
                            </option>
                          ))}
                        </select>
                        {app.email_sent && (
                          <span
                            title={app.sent_at ? `Email sent at ${app.sent_at}` : 'Email sent'}
                            className="inline-flex items-center rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-medium text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                          >
                            Sent
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="px-5 py-3.5">
                      {app.pdf_filename ? (
                        <a
                          href={getPdfUrl(app.pdf_url || app.pdf_filename)}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1.5 text-xs font-medium text-brand-600 transition hover:text-brand-700 hover:underline dark:text-brand-400 dark:hover:text-brand-300"
                        >
                          <FileText className="h-3.5 w-3.5" />
                          {app.pdf_filename}
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      ) : (
                        <span className="text-xs text-slate-400">—</span>
                      )}
                    </td>
                    <td className="px-5 py-3.5 text-right">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => setSelectedApp(app)}
                          className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 transition hover:bg-slate-100 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                        >
                          Email
                        </button>
                        <button
                          type="button"
                          onClick={() => handleDelete(app.id, app.company)}
                          title="Delete application"
                          className="rounded-lg p-1.5 text-slate-400 transition hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/50 dark:hover:text-rose-400"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Saved email modal */}
      {selectedApp && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm"
          onClick={() => setSelectedApp(null)}
        >
          <div
            className="card max-h-[85vh] w-full max-w-xl overflow-y-auto p-6"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-4">
              <div>
                <div className="inline-flex items-center gap-1.5 text-xs font-medium text-brand-600 dark:text-brand-400">
                  <Mail className="h-3.5 w-3.5" />
                  Saved Application Email
                </div>
                <h3 className="mt-1 text-lg font-semibold text-slate-900 dark:text-white">
                  {selectedApp.role} at {selectedApp.company}
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setSelectedApp(null)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800 dark:hover:text-slate-200"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="mt-4 space-y-3 text-sm">
              <div className="rounded-xl bg-slate-50 px-3.5 py-2.5 dark:bg-slate-800/70">
                <div className="text-[11px] font-medium uppercase tracking-wide text-slate-400">To</div>
                <div className="text-slate-800 dark:text-slate-100">
                  {selectedApp.email?.to || selectedApp.hr_email || '—'}
                </div>
              </div>
              <div className="rounded-xl bg-slate-50 px-3.5 py-2.5 dark:bg-slate-800/70">
                <div className="text-[11px] font-medium uppercase tracking-wide text-slate-400">Subject</div>
                <div className="font-medium text-slate-800 dark:text-slate-100">
                  {selectedApp.email?.subject || '—'}
                </div>
              </div>
              <div className="rounded-xl bg-slate-50 px-3.5 py-3 dark:bg-slate-800/70">
                <div className="mb-1 text-[11px] font-medium uppercase tracking-wide text-slate-400">Body</div>
                <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed text-slate-700 dark:text-slate-200">
                  {selectedApp.email?.body || '—'}
                </pre>
              </div>
              {selectedApp.google_form_url && (
                <div className="rounded-xl bg-slate-50 px-3.5 py-2.5 dark:bg-slate-800/70">
                  <div className="text-[11px] font-medium uppercase tracking-wide text-slate-400">
                    Google Form
                  </div>
                  <a
                    href={selectedApp.google_form_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:underline dark:text-brand-400"
                  >
                    {selectedApp.google_form_url}
                    <ExternalLink className="h-3 w-3" />
                  </a>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
