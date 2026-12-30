import { useMemo, useState } from 'react'
import { deleteApplication, getPdfUrl, updateApplicationStatus } from '../api'
import { Dialog, Notice, PageHeader } from '../components/ui'

const STATUS_OPTIONS = ['Applied', 'Interview', 'Rejected']

const STATUS_DOTS = { Applied: 'bg-muted', Interview: 'bg-accent', Rejected: 'bg-danger' }

function formatDate(value) {
  const date = new Date(`${value}T00:00:00`)
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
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
      onApplicationsChange((prev) => prev.map((item) => (item.id === id ? updated : item)))
    } catch (err) {
      setError(err.message || 'Could not update application status.')
    } finally {
      setUpdatingId('')
    }
  }

  const handleDelete = async (id, label) => {
    if (!window.confirm(`Delete ${label}? Its saved PDF is deleted too.`)) {
      return
    }
    setError('')
    try {
      await deleteApplication(id)
      onApplicationsChange((prev) => prev.filter((item) => item.id !== id))
      if (selectedApp?.id === id) setSelectedApp(null)
    } catch (err) {
      setError(err.message || 'Could not delete application.')
    }
  }

  if (applications.length === 0) {
    return (
      <>
        <PageHeader title="History">Applications you send or save are listed here.</PageHeader>
        <button type="button" onClick={onGoToApply} className="btn btn-primary">
          Write your first application
        </button>
      </>
    )
  }

  const nameOf = (app) => [app.role, app.company !== '—' && app.company].filter(Boolean).join(' at ')
  const cell = 'block py-0.5 md:table-cell md:py-4 md:pr-6 md:align-baseline'

  return (
    <>
      <PageHeader title="History" />

      <div className="flex flex-wrap items-center justify-between gap-x-8 gap-y-3">
        <div role="group" aria-label="Filter by status" className="flex flex-wrap gap-x-5">
          {['All', ...STATUS_OPTIONS].map((key) => (
            <button
              key={key}
              type="button"
              aria-pressed={statusFilter === key}
              onClick={() => setStatusFilter(key)}
              className={`border-b-2 py-2 ${
                statusFilter === key ? 'border-accent font-semibold' : 'border-transparent text-muted hover:text-ink'
              }`}
            >
              {key} <span className="text-sm font-normal tabular-nums text-muted">{counts[key]}</span>
            </button>
          ))}
        </div>
        <input
          type="search"
          aria-label="Search applications"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search role or company"
          className="input sm:w-64"
        />
      </div>

      {error && (
        <Notice tone="error" className="mt-4">
          {error}
        </Notice>
      )}

      {filtered.length === 0 ? (
        <p className="mt-6 border-t border-line pt-6 text-muted">No applications match this search or filter.</p>
      ) : (
        <table className="mt-4 block w-full text-left md:table">
          <thead className="hidden text-sm text-muted md:table-header-group">
            <tr className="border-b border-line">
              {['Application', 'Date', 'Status', 'Email', 'CV'].map((heading) => (
                <th key={heading} scope="col" className="py-2 pr-6 font-normal">
                  {heading}
                </th>
              ))}
              <th scope="col">
                <span className="sr-only">Delete</span>
              </th>
            </tr>
          </thead>
          <tbody className="block border-t border-line md:table-row-group md:border-t-0">
            {filtered.map((app) => (
              <tr key={app.id} className="block border-b border-line py-4 md:table-row md:py-0">
                <td className={cell}>
                  <div className="font-semibold">{app.role}</div>
                  {app.company !== '—' && <div className="text-sm text-muted">{app.company}</div>}
                </td>
                <td className={`${cell} whitespace-nowrap text-sm tabular-nums text-muted`}>{formatDate(app.date)}</td>
                <td className={cell}>
                  <span className="inline-flex items-center gap-2">
                    <span aria-hidden className={`h-2 w-2 rounded-full ${STATUS_DOTS[app.status] || 'bg-muted'}`} />
                    <select
                      aria-label={`Status of ${nameOf(app)}`}
                      value={app.status}
                      disabled={updatingId === app.id}
                      onChange={(e) => handleStatusChange(app.id, e.target.value)}
                      className="cursor-pointer rounded-sm bg-surface py-1 text-sm"
                    >
                      {STATUS_OPTIONS.map((option) => (
                        <option key={option}>{option}</option>
                      ))}
                    </select>
                  </span>
                </td>
                <td className={`${cell} text-sm`}>
                  <button type="button" onClick={() => setSelectedApp(app)} className="link">
                    {app.email_sent ? 'Sent' : 'Draft'}
                  </button>
                  {!app.email_sent && app.email_status && (
                    <span className="ml-2 text-warn" title="Sending was interrupted. Check your Sent folder.">
                      Unconfirmed
                    </span>
                  )}
                </td>
                <td className={`${cell} text-sm`}>
                  {app.pdf_filename && (
                    <a
                      href={getPdfUrl(app.pdf_url || app.pdf_filename)}
                      target="_blank"
                      rel="noreferrer"
                      className="link"
                    >
                      Open PDF
                    </a>
                  )}
                </td>
                <td className={`${cell} md:pr-0 md:text-right`}>
                  <button
                    type="button"
                    aria-label={`Delete ${nameOf(app)}`}
                    onClick={() => handleDelete(app.id, nameOf(app))}
                    className="text-sm text-muted underline-offset-[3px] hover:text-danger hover:underline"
                  >
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {selectedApp && (
        <Dialog
          title={nameOf(selectedApp)}
          onClose={() => setSelectedApp(null)}
          footer={
            <button type="button" onClick={() => setSelectedApp(null)} className="btn">
              Close
            </button>
          }
        >
          <dl className="grid grid-cols-[4.5rem_minmax(0,1fr)] gap-y-1.5 text-sm [&>dd]:break-words [&>dt]:text-muted">
            <dt>To</dt>
            <dd>{selectedApp.email?.to || selectedApp.hr_email || 'No address'}</dd>
            <dt>Subject</dt>
            <dd>{selectedApp.email?.subject}</dd>
            {selectedApp.google_form_url && (
              <>
                <dt>Form</dt>
                <dd>
                  <a href={selectedApp.google_form_url} target="_blank" rel="noreferrer" className="link break-all">
                    {selectedApp.google_form_url}
                  </a>
                </dd>
              </>
            )}
          </dl>
          <p className="mt-4 max-h-[50vh] overflow-y-auto whitespace-pre-line border-t border-line pt-4 leading-relaxed">
            {selectedApp.email?.body}
          </p>
        </Dialog>
      )}
    </>
  )
}
