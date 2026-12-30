import { useEffect, useState } from 'react'
import { checkCvPages, downloadPreviewPdf, saveApplication, sendApplicationEmail } from '../api'
import CvEditor from './CvEditor'
import CvPreview from './CvPreview'
import { Dialog, Field, Notice, PageHeader } from './ui'

export default function ResultView({
  initialResult,
  jobDescription,
  hrEmail,
  googleFormUrl,
  emailStatus,
  onBack,
  onSaved,
  onGoToHistory,
  onStartNew,
  onSent,
}) {
  const [company, setCompany] = useState(initialResult.company || '')
  const [role, setRole] = useState(initialResult.role || 'Target Role')
  const [date, setDate] = useState(initialResult.date || new Date().toISOString().slice(0, 10))
  const [cv, setCv] = useState(initialResult.cv)
  const [email, setEmail] = useState({
    to: initialResult.email?.to || hrEmail || '',
    subject: initialResult.email?.subject || '',
    body: initialResult.email?.body || '',
  })
  const [cvMode, setCvMode] = useState('preview')
  const [copied, setCopied] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [sending, setSending] = useState(false)
  const [showSendConfirm, setShowSendConfirm] = useState(false)
  const [showSmtpGuide, setShowSmtpGuide] = useState(false)
  const [savedRecord, setSavedRecord] = useState(null)
  const [error, setError] = useState('')
  const [sendWarning, setSendWarning] = useState('')
  const [pageCount, setPageCount] = useState(1)

  const ats = initialResult.ats || null
  const warnings = initialResult.warnings || []
  const changes = initialResult.changes || []

  useEffect(() => {
    let cancelled = false
    const timer = setTimeout(async () => {
      try {
        const { pages } = await checkCvPages(cv)
        if (!cancelled) setPageCount(pages)
      } catch {
        // Only a hint: real PDF problems are reported on download, save or send
      }
    }, 600)
    return () => {
      cancelled = true
      clearTimeout(timer)
    }
  }, [cv])

  const mailtoHref = `mailto:${encodeURIComponent(email.to || '')}?subject=${encodeURIComponent(
    email.subject || ''
  )}&body=${encodeURIComponent(email.body || '')}`

  const handleCopyEmail = async () => {
    const formatted = `To: ${email.to}\nSubject: ${email.subject}\n\n${email.body}`
    try {
      await navigator.clipboard.writeText(formatted)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {
      setError('Could not copy automatically. Please select and copy the text manually.')
    }
  }

  const pdfLabel = (company.trim() || role.trim() || 'cv')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '')
  const previewPdfFilename = `${pdfLabel}-${date}.pdf`

  const handleDownloadPdf = async () => {
    setError('')
    setDownloading(true)
    try {
      await downloadPreviewPdf(company.trim() || role.trim() || 'cv', date, cv)
    } catch (err) {
      setError(err.message || 'Could not download PDF.')
    } finally {
      setDownloading(false)
    }
  }

  const handleSave = async () => {
    if (!role.trim()) {
      setError('Role is required before saving.')
      return
    }
    setError('')
    setSaving(true)
    try {
      const saved = await saveApplication({
        company: company.trim(),
        role: role.trim(),
        date: date.trim(),
        hr_email: email.to.trim(),
        google_form_url: googleFormUrl.trim(),
        job_description: jobDescription,
        cv,
        email,
        status: 'Applied',
        application_id: savedRecord?.id || '',
      })
      setSavedRecord(saved)
      onSaved(saved)
    } catch (err) {
      setError(err.message || 'Failed to save application.')
    } finally {
      setSaving(false)
    }
  }

  const handleSendClick = () => {
    setError('')
    if (!email.to.trim() || !email.to.includes('@')) {
      setError('Please enter a valid recruiter email address in the "To (HR Email)" box before sending.')
      return
    }
    if (!emailStatus?.configured) {
      setShowSmtpGuide(true)
      return
    }
    setShowSendConfirm(true)
  }

  const handleConfirmSend = async () => {
    setShowSendConfirm(false)
    setError('')
    setSendWarning('')
    setSending(true)
    try {
      const resp = await sendApplicationEmail({
        company: company.trim(),
        role: role.trim() || 'Target Role',
        date: date.trim(),
        hr_email: email.to.trim(),
        google_form_url: googleFormUrl.trim(),
        job_description: jobDescription,
        cv,
        email,
        application_id: savedRecord?.id || '',
      })
      onSaved(resp.application)
      if (resp.sent) {
        onSent(resp.application, resp.warning) // replaces this view with a blank form
        return
      }
      // Delivery is uncertain: keep the draft so it can be checked and sent again
      setSendWarning(resp.warning || '')
      setSavedRecord(resp.application)
    } catch (err) {
      const msg = err.message || 'Could not send email.'
      setError(msg)
      if (msg.toLowerCase().includes('not configured') || msg.toLowerCase().includes('smtp')) {
        setShowSmtpGuide(true)
      }
    } finally {
      setSending(false)
    }
  }

  const setEmailField = (key) => (e) => setEmail((prev) => ({ ...prev, [key]: e.target.value }))
  const usedAi = initialResult.mode && initialResult.mode !== 'local'

  return (
    <>
      <button type="button" onClick={onBack} className="quiet mb-3">
        ← Back to job post
      </button>
      <PageHeader
        title={[role || 'Application', company].filter(Boolean).join(' at ')}
        actions={
          <>
            <button type="button" onClick={handleDownloadPdf} disabled={downloading} className="btn">
              {downloading ? 'Preparing…' : 'Download PDF'}
            </button>
            <button type="button" onClick={handleSave} disabled={saving || sending} className="btn">
              {saving ? 'Saving…' : savedRecord ? 'Update saved' : 'Save without sending'}
            </button>
          </>
        }
      />

      <div className="space-y-3">
        {error && <Notice tone="error">{error}</Notice>}
        {sendWarning && <Notice tone="warn">{sendWarning}</Notice>}
        {savedRecord && (
          <Notice tone="success">
            Saved to History.{' '}
            <button type="button" onClick={onGoToHistory} className="link">
              View in History
            </button>{' '}
            or{' '}
            <button type="button" onClick={onStartNew} className="link">
              Start new application
            </button>
          </Notice>
        )}
        {(warnings.length > 0 || pageCount > 1) && (
          <Notice tone="warn">
            <p className="font-semibold">Check before sending</p>
            <ul className="mt-1 list-disc space-y-0.5 pl-4">
              {pageCount > 1 && (
                <li>
                  Your CV is {pageCount} pages, even at the smallest text size. Remove some points or skills to fit
                  one page.
                </li>
              )}
              {warnings.map((text) => (
                <li key={text}>{text}</li>
              ))}
            </ul>
          </Notice>
        )}
      </div>

      <div className="mt-6 grid items-start gap-8 xl:grid-cols-[minmax(0,1fr)_26rem]">
        <section aria-label="CV" className="min-w-0">
          <div className="mb-3 flex items-baseline justify-between gap-4">
            <h2 className="text-lg">CV</h2>
            <div className="flex gap-4 text-sm">
              {['preview', 'edit'].map((mode) => (
                <button
                  key={mode}
                  type="button"
                  aria-pressed={cvMode === mode}
                  onClick={() => setCvMode(mode)}
                  className={`border-b-2 pb-0.5 ${
                    cvMode === mode ? 'border-accent font-semibold' : 'border-transparent text-muted hover:text-ink'
                  }`}
                >
                  {mode === 'preview' ? 'Preview' : 'Edit'}
                </button>
              ))}
            </div>
          </div>
          <div className={`rounded border border-line ${cvMode === 'preview' ? 'bg-canvas p-3 sm:p-6' : ''}`}>
            {cvMode === 'preview' ? <CvPreview cv={cv} /> : <CvEditor cv={cv} setCv={setCv} />}
          </div>
        </section>

        <div className="min-w-0 space-y-8">
          <section aria-label="Email">
            <div className="mb-3 flex items-baseline justify-between gap-4">
              <h2 className="text-lg">Email</h2>
              <button type="button" onClick={handleCopyEmail} className="quiet">
                {copied ? 'Copied' : 'Copy text'}
              </button>
            </div>
            <div className="rounded border border-line focus-within:border-muted">
              <label className="flex items-baseline gap-3 border-b border-line px-4">
                <span className="w-14 shrink-0 text-sm text-muted">To</span>
                <input
                  type="email"
                  value={email.to}
                  onChange={setEmailField('to')}
                  placeholder="recruiter@company.com"
                  className="w-full bg-transparent py-2.5 placeholder:text-muted/80 focus:outline-none"
                />
              </label>
              <label className="flex items-baseline gap-3 border-b border-line px-4">
                <span className="w-14 shrink-0 text-sm text-muted">Subject</span>
                <input
                  type="text"
                  value={email.subject}
                  onChange={setEmailField('subject')}
                  className="w-full bg-transparent py-2.5 focus:outline-none"
                />
              </label>
              <textarea
                aria-label="Email text"
                rows={17}
                value={email.body}
                onChange={setEmailField('body')}
                className="block w-full resize-y bg-transparent px-4 py-3 leading-relaxed focus:outline-none"
              />
              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-4 py-3">
                <span className="min-w-0 break-all text-sm text-muted">Attached: {previewPdfFilename}</span>
                <button
                  type="button"
                  onClick={handleSendClick}
                  disabled={sending || saving}
                  className="btn btn-primary ml-auto"
                >
                  {sending ? 'Sending…' : 'Send application'}
                </button>
              </div>
            </div>
            {googleFormUrl && (
              <p className="mt-3 text-sm">
                This job also has a form:{' '}
                <a href={googleFormUrl} target="_blank" rel="noreferrer" className="link break-all">
                  {googleFormUrl}
                </a>
              </p>
            )}
          </section>

          <section aria-label="Details" className="border-t border-line pt-6">
            <h2 className="mb-4 text-lg">Details</h2>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Role" className="sm:col-span-2">
                <input type="text" value={role} onChange={(e) => setRole(e.target.value)} className="input" />
              </Field>
              <Field label="Company">
                <input
                  type="text"
                  value={company}
                  onChange={(e) => setCompany(e.target.value)}
                  placeholder="Not in the post"
                  className="input"
                />
              </Field>
              <Field label="Date">
                <input type="date" value={date} onChange={(e) => setDate(e.target.value)} className="input" />
              </Field>
            </div>
          </section>

          {ats && (
            <section aria-label="Skills match" className="border-t border-line pt-6 text-sm">
              <h2 className="text-lg">
                {ats.score === null ? 'Skills match' : `${ats.score}% skills match`}
              </h2>
              {ats.score === null ? (
                <p className="mt-2 text-muted">This job post names no specific skills to compare.</p>
              ) : (
                <dl className="mt-3 space-y-3">
                  {ats.matched?.length > 0 && (
                    <div>
                      <dt className="text-muted">In your CV</dt>
                      <dd>{ats.matched.join(', ')}</dd>
                    </div>
                  )}
                  {ats.missing?.length > 0 && (
                    <div>
                      <dt className="text-muted">In the post, not in your CV</dt>
                      <dd>{ats.missing.join(', ')}</dd>
                    </div>
                  )}
                </dl>
              )}
            </section>
          )}
        </div>
      </div>

      <div className="mt-8 border-t border-line pt-6 text-sm">
        {initialResult.notice && <p className="max-w-[75ch] text-muted">{initialResult.notice}</p>}
        {usedAi && changes.length > 0 && (
          <details className="mt-4">
            <summary className="cursor-pointer font-medium">
              Compare the AI wording with your profile ({changes.length})
            </summary>
            <div className="mt-4 space-y-6">
              {changes.map((change, idx) => (
                <div key={idx}>
                  <h3>{change.section}</h3>
                  <div className="mt-2 grid gap-x-8 gap-y-3 md:grid-cols-2">
                    <div>
                      <div className="text-muted">Your profile</div>
                      <p className="whitespace-pre-line">{change.before || 'Empty'}</p>
                    </div>
                    <div>
                      <div className="text-muted">AI version</div>
                      <p className="whitespace-pre-line">{change.after || 'Empty'}</p>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </details>
        )}
      </div>

      {showSendConfirm && (
        <Dialog
          title="Send this application?"
          onClose={() => setShowSendConfirm(false)}
          footer={
            <>
              <button type="button" onClick={() => setShowSendConfirm(false)} className="btn">
                Keep editing
              </button>
              <button type="button" onClick={handleConfirmSend} className="btn btn-primary">
                Send now
              </button>
            </>
          }
        >
          <dl className="grid grid-cols-[5.5rem_minmax(0,1fr)] gap-y-2 [&>dd]:break-words [&>dt]:text-muted">
            <dt>From</dt>
            <dd>{emailStatus?.user}</dd>
            <dt>To</dt>
            <dd className="font-semibold">{email.to}</dd>
            <dt>Subject</dt>
            <dd>{email.subject}</dd>
            <dt>Attached</dt>
            <dd>
              {previewPdfFilename}
              {pageCount > 1 ? ` (${pageCount} pages)` : ''}
            </dd>
          </dl>
        </Dialog>
      )}

      {showSmtpGuide && (
        <Dialog
          title="Set up email sending"
          onClose={() => setShowSmtpGuide(false)}
          footer={
            <>
              <a href={mailtoHref} className="btn">
                Open in mail app
              </a>
              <button type="button" onClick={() => setShowSmtpGuide(false)} className="btn btn-primary">
                Got it
              </button>
            </>
          }
        >
          <ol className="list-decimal space-y-2 pl-5">
            <li>
              Turn on 2-Step Verification for your Google account, then create an{' '}
              <a href="https://myaccount.google.com/apppasswords" target="_blank" rel="noreferrer" className="link">
                App Password
              </a>
              .
            </li>
            <li>
              Add these lines to <code>backend/.env</code>, then refresh this page:
            </li>
          </ol>
          <pre className="mt-3 overflow-x-auto rounded bg-canvas p-3 text-sm">{`SMTP_HOST=smtp.gmail.com
SMTP_PORT=465
SMTP_USER=yourgmail@gmail.com
SMTP_PASSWORD=your_app_password
SMTP_FROM_NAME=${cv.name || 'Your Name'}`}</pre>
          <p className="mt-3 text-sm text-muted">
            Refreshing clears this draft, so save it first. If you use your mail app instead, attach the PDF yourself.
          </p>
        </Dialog>
      )}
    </>
  )
}
