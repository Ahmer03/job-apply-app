import { useState } from 'react'
import {
  ArrowLeft,
  Check,
  CheckCircle2,
  Copy,
  Download,
  Edit3,
  ExternalLink,
  Eye,
  FileCheck2,
  Info,
  Loader2,
  Mail,
  Plus,
  Save,
  Send,
  ShieldCheck,
  Trash2,
  X,
} from 'lucide-react'
import { downloadPreviewPdf, saveApplication, sendApplicationEmail } from '../api'

export default function ResultView({
  initialResult,
  jobDescription,
  hrEmail,
  googleFormUrl,
  emailStatus,
  onBack,
  onSaved,
  onGoToHistory,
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
  const [skillInput, setSkillInput] = useState('')
  const [copied, setCopied] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [saving, setSaving] = useState(false)
  const [sending, setSending] = useState(false)
  const [showSendConfirm, setShowSendConfirm] = useState(false)
  const [showSmtpGuide, setShowSmtpGuide] = useState(false)
  const [sentRecord, setSentRecord] = useState(null)
  const [savedRecord, setSavedRecord] = useState(null)
  const [error, setError] = useState('')

  const ats = initialResult.ats || null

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
      })
      setSentRecord(resp.application)
      setSavedRecord(resp.application)
      onSaved(resp.application)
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

  const updateExperienceBullet = (expIdx, bulletIdx, value) => {
    const next = [...(cv.experience || [])]
    const bullets = [...(next[expIdx].bullets || [])]
    bullets[bulletIdx] = value
    next[expIdx] = { ...next[expIdx], bullets }
    setCv({ ...cv, experience: next })
  }

  const addExperienceBullet = (expIdx) => {
    const next = [...(cv.experience || [])]
    next[expIdx] = { ...next[expIdx], bullets: [...(next[expIdx].bullets || []), ''] }
    setCv({ ...cv, experience: next })
  }

  const removeExperienceBullet = (expIdx, bulletIdx) => {
    const next = [...(cv.experience || [])]
    next[expIdx] = {
      ...next[expIdx],
      bullets: (next[expIdx].bullets || []).filter((_, i) => i !== bulletIdx),
    }
    setCv({ ...cv, experience: next })
  }

  const updateProjectBullet = (projIdx, bulletIdx, value) => {
    const next = [...(cv.projects || [])]
    const bullets = [...(next[projIdx].bullets || [])]
    bullets[bulletIdx] = value
    next[projIdx] = { ...next[projIdx], bullets }
    setCv({ ...cv, projects: next })
  }

  const addProjectBullet = (projIdx) => {
    const next = [...(cv.projects || [])]
    next[projIdx] = { ...next[projIdx], bullets: [...(next[projIdx].bullets || []), ''] }
    setCv({ ...cv, projects: next })
  }

  const removeProjectBullet = (projIdx, bulletIdx) => {
    const next = [...(cv.projects || [])]
    next[projIdx] = {
      ...next[projIdx],
      bullets: (next[projIdx].bullets || []).filter((_, i) => i !== bulletIdx),
    }
    setCv({ ...cv, projects: next })
  }

  const addSkill = () => {
    const trimmed = skillInput.trim()
    if (!trimmed) return
    if (!(cv.skills || []).includes(trimmed)) {
      setCv({ ...cv, skills: [...(cv.skills || []), trimmed] })
    }
    setSkillInput('')
  }

  const removeSkill = (idx) => {
    setCv({ ...cv, skills: (cv.skills || []).filter((_, i) => i !== idx) })
  }

  const scoreColor =
    !ats
      ? ''
      : ats.score >= 70
      ? 'text-emerald-700 bg-emerald-50 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800/60'
      : ats.score >= 45
      ? 'text-amber-700 bg-amber-50 border-amber-200 dark:bg-amber-950/50 dark:text-amber-300 dark:border-amber-800/60'
      : 'text-slate-700 bg-slate-100 border-slate-200 dark:bg-slate-800 dark:text-slate-200 dark:border-slate-700'

  return (
    <div className="space-y-5">
      {/* Top action bar */}
      <div className="card p-4 sm:p-5">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex items-start gap-3">
            <button
              type="button"
              onClick={onBack}
              className="btn-secondary shrink-0 px-3 py-2 text-xs"
              title="Back to job description"
            >
              <ArrowLeft className="h-4 w-4" />
              Back
            </button>
            <div>
              <h2 className="text-lg font-semibold text-slate-900 dark:text-white">
                Review &amp; Send Your Application
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Review your tailored ATS CV and email, then click <strong>Send Email + CV</strong> to send directly with the PDF attached.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleDownloadPdf}
              disabled={downloading}
              className="btn-secondary"
            >
              {downloading ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Download className="h-4 w-4" />
              )}
              Download PDF
            </button>
            <button type="button" onClick={handleCopyEmail} className="btn-secondary">
              {copied ? (
                <>
                  <Check className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
                  Copied!
                </>
              ) : (
                <>
                  <Copy className="h-4 w-4" />
                  Copy email
                </>
              )}
            </button>
            <button
              type="button"
              onClick={handleSave}
              disabled={saving}
              className="btn-secondary"
            >
              {saving ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : savedRecord ? (
                <FileCheck2 className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
              ) : (
                <Save className="h-4 w-4" />
              )}
              {savedRecord ? 'Saved' : 'Save only'}
            </button>
            <button
              type="button"
              onClick={handleSendClick}
              disabled={sending}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-600 px-4 py-2.5 text-sm font-medium text-white shadow-sm transition hover:bg-emerald-700 focus:outline-none focus:ring-2 focus:ring-emerald-500/30 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {sending ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Sending...
                </>
              ) : sentRecord ? (
                <>
                  <CheckCircle2 className="h-4 w-4" />
                  Sent! Send again
                </>
              ) : (
                <>
                  <Send className="h-4 w-4" />
                  Send Email + CV
                </>
              )}
            </button>
          </div>
        </div>

        {/* Metadata strip */}
        <div className="mt-4 grid gap-3 border-t border-slate-100 pt-4 sm:grid-cols-3 dark:border-slate-800">
          <div>
            <label className="label">Company (optional, used for PDF name)</label>
            <input
              type="text"
              value={company}
              onChange={(e) => setCompany(e.target.value)}
              placeholder="Not mentioned in JD"
              className="input py-2"
            />
          </div>
          <div>
            <label className="label">Role</label>
            <input
              type="text"
              value={role}
              onChange={(e) => setRole(e.target.value)}
              className="input py-2"
            />
          </div>
          <div>
            <label className="label">Date</label>
            <input
              type="date"
              value={date}
              onChange={(e) => setDate(e.target.value)}
              className="input py-2"
            />
          </div>
        </div>

        {/* ATS keyword match summary */}
        {ats && (
          <div className="mt-4 rounded-xl border border-slate-200/80 bg-slate-50/70 p-3.5 dark:border-slate-800 dark:bg-slate-800/40">
            <div className="flex flex-wrap items-center gap-3">
              <span className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold ${scoreColor}`}>
                <ShieldCheck className="h-3.5 w-3.5" />
                ATS Keyword Match: {ats.score}%
              </span>
              {ats.matched?.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                    Matched:
                  </span>
                  {ats.matched.map((kw) => (
                    <span
                      key={kw}
                      className="rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700 dark:border-emerald-800/60 dark:bg-emerald-950/50 dark:text-emerald-300"
                    >
                      {kw}
                    </span>
                  ))}
                </div>
              )}
              {ats.missing?.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                    Not in your CV:
                  </span>
                  {ats.missing.map((kw) => (
                    <span
                      key={kw}
                      className="rounded-full border border-slate-200 bg-white px-2 py-0.5 text-[11px] text-slate-500 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-400"
                    >
                      {kw}
                    </span>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {initialResult.notice && (
          <div className="mt-3 flex items-start gap-2 rounded-xl border border-brand-200 bg-brand-50/70 px-3.5 py-2.5 text-xs text-brand-800 dark:border-brand-800/60 dark:bg-brand-950/40 dark:text-brand-200">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            <span>{initialResult.notice}</span>
          </div>
        )}

        {sentRecord && (
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-800 dark:border-emerald-800/60 dark:bg-emerald-950/40 dark:text-emerald-200">
            <span className="inline-flex items-center gap-2">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
              Email sent to <strong>{sentRecord.hr_email}</strong> with{' '}
              <strong>outputs/{sentRecord.pdf_filename}</strong> attached and saved to History!
            </span>
            <button
              type="button"
              onClick={onGoToHistory}
              className="font-semibold underline hover:text-emerald-900 dark:hover:text-white"
            >
              View in History
            </button>
          </div>
        )}

        {!sentRecord && savedRecord && (
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-xs text-emerald-800 dark:border-emerald-800/60 dark:bg-emerald-950/40 dark:text-emerald-200">
            <span>
              Saved as <strong>outputs/{savedRecord.pdf_filename}</strong> and added to{' '}
              <strong>data/applications.json</strong>.
            </span>
            <button
              type="button"
              onClick={onGoToHistory}
              className="font-semibold underline hover:text-emerald-900 dark:hover:text-white"
            >
              View in History
            </button>
          </div>
        )}

        {error && (
          <div className="mt-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs text-rose-700 dark:border-rose-800/60 dark:bg-rose-950/40 dark:text-rose-300">
            {error}
          </div>
        )}
      </div>

      {/* Side-by-side workspace */}
      <div className="grid gap-5 lg:grid-cols-12">
        {/* Left: Tailored CV */}
        <div className="card flex flex-col overflow-hidden lg:col-span-7">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5 dark:border-slate-800">
            <div className="text-sm font-semibold text-slate-900 dark:text-white">
              Tailored ATS CV
            </div>
            <div className="inline-flex rounded-lg bg-slate-100 p-0.5 dark:bg-slate-800">
              <button
                type="button"
                onClick={() => setCvMode('preview')}
                className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium transition ${
                  cvMode === 'preview'
                    ? 'bg-white text-slate-900 shadow-sm dark:bg-slate-700 dark:text-white'
                    : 'text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200'
                }`}
              >
                <Eye className="h-3.5 w-3.5" />
                Preview
              </button>
              <button
                type="button"
                onClick={() => setCvMode('edit')}
                className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium transition ${
                  cvMode === 'edit'
                    ? 'bg-white text-slate-900 shadow-sm dark:bg-slate-700 dark:text-white'
                    : 'text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200'
                }`}
              >
                <Edit3 className="h-3.5 w-3.5" />
                Edit CV
              </button>
            </div>
          </div>

          {cvMode === 'preview' ? (
            <div className="bg-slate-100/70 p-4 sm:p-6 dark:bg-slate-950/60">
              <article className="mx-auto rounded-lg border border-slate-200 bg-white p-6 text-slate-800 shadow-sm sm:p-8">
                <header className="border-b border-slate-800 pb-3">
                  <h3 className="text-xl font-bold tracking-tight text-slate-900">
                    {cv.name || 'Your Name'}
                  </h3>
                  {cv.title && <p className="text-xs font-medium text-slate-600">{cv.title}</p>}
                  <p className="mt-1.5 flex flex-wrap gap-x-2 text-[11px] text-slate-600">
                    {[
                      cv.location,
                      cv.email,
                      cv.phone,
                      ...(cv.links || []).map((l) => l.label || l.url),
                    ]
                      .filter(Boolean)
                      .join('  |  ')}
                  </p>
                </header>

                {cv.summary && (
                  <section className="mt-4">
                    <h4 className="border-b border-slate-300 pb-0.5 text-[11px] font-bold uppercase tracking-wider text-slate-700">
                      Summary
                    </h4>
                    <p className="mt-1.5 text-xs leading-relaxed text-slate-700">{cv.summary}</p>
                  </section>
                )}

                {cv.skills?.length > 0 && (
                  <section className="mt-4">
                    <h4 className="border-b border-slate-300 pb-0.5 text-[11px] font-bold uppercase tracking-wider text-slate-700">
                      Skills
                    </h4>
                    <p className="mt-1.5 text-xs leading-relaxed text-slate-700">
                      {cv.skills.join('  •  ')}
                    </p>
                  </section>
                )}

                {cv.experience?.length > 0 && (
                  <section className="mt-4">
                    <h4 className="border-b border-slate-300 pb-0.5 text-[11px] font-bold uppercase tracking-wider text-slate-700">
                      Experience
                    </h4>
                    <div className="mt-2 space-y-3">
                      {cv.experience.map((exp, idx) => (
                        <div key={idx}>
                          <div className="flex items-baseline justify-between gap-2">
                            <span className="text-xs font-bold text-slate-900">
                              {exp.role}
                              {exp.company ? ` — ${exp.company}` : ''}
                            </span>
                            <span className="shrink-0 text-[11px] text-slate-500">{exp.dates}</span>
                          </div>
                          {exp.location && (
                            <p className="text-[11px] italic text-slate-500">{exp.location}</p>
                          )}
                          <ul className="mt-1 space-y-0.5 pl-4 text-xs leading-snug text-slate-700 list-disc">
                            {(exp.bullets || [])
                              .filter((b) => b.trim())
                              .map((b, bIdx) => (
                                <li key={bIdx}>{b}</li>
                              ))}
                          </ul>
                        </div>
                      ))}
                    </div>
                  </section>
                )}

                {cv.projects?.length > 0 && (
                  <section className="mt-4">
                    <h4 className="border-b border-slate-300 pb-0.5 text-[11px] font-bold uppercase tracking-wider text-slate-700">
                      Projects
                    </h4>
                    <div className="mt-2 space-y-2.5">
                      {cv.projects.map((proj, idx) => (
                        <div key={idx}>
                          <div className="flex items-baseline justify-between gap-2">
                            <span className="text-xs font-bold text-slate-900">{proj.name}</span>
                            <span className="shrink-0 text-[11px] text-slate-500">{proj.dates}</span>
                          </div>
                          {proj.tech && (
                            <p className="text-[11px] italic text-slate-500">{proj.tech}</p>
                          )}
                          <ul className="mt-1 space-y-0.5 pl-4 text-xs leading-snug text-slate-700 list-disc">
                            {(proj.bullets || [])
                              .filter((b) => b.trim())
                              .map((b, bIdx) => (
                                <li key={bIdx}>{b}</li>
                              ))}
                          </ul>
                        </div>
                      ))}
                    </div>
                  </section>
                )}

                {cv.education?.length > 0 && (
                  <section className="mt-4">
                    <h4 className="border-b border-slate-300 pb-0.5 text-[11px] font-bold uppercase tracking-wider text-slate-700">
                      Education
                    </h4>
                    <div className="mt-2 space-y-1.5">
                      {cv.education.map((edu, idx) => (
                        <div key={idx}>
                          <div className="flex items-baseline justify-between gap-2">
                            <span className="text-xs font-bold text-slate-900">
                              {edu.degree}
                              {edu.school ? ` — ${edu.school}` : ''}
                            </span>
                            <span className="shrink-0 text-[11px] text-slate-500">{edu.dates}</span>
                          </div>
                          {(edu.location || edu.details) && (
                            <p className="text-[11px] text-slate-600">
                              {[edu.location, edu.details].filter(Boolean).join(' | ')}
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  </section>
                )}

                {cv.certifications?.length > 0 && (
                  <section className="mt-4">
                    <h4 className="border-b border-slate-300 pb-0.5 text-[11px] font-bold uppercase tracking-wider text-slate-700">
                      Certifications
                    </h4>
                    <ul className="mt-1.5 space-y-0.5 pl-4 text-xs text-slate-700 list-disc">
                      {cv.certifications.map((cert, idx) => (
                        <li key={idx}>
                          {cert.name}
                          {cert.issuer ? ` — ${cert.issuer}` : ''}
                          {cert.date ? ` (${cert.date})` : ''}
                        </li>
                      ))}
                    </ul>
                  </section>
                )}
              </article>
            </div>
          ) : (
            <div className="max-h-[760px] space-y-5 overflow-y-auto p-5">
              <div>
                <label className="label">Headline / Title</label>
                <input
                  type="text"
                  value={cv.title || ''}
                  onChange={(e) => setCv({ ...cv, title: e.target.value })}
                  className="input"
                />
              </div>

              <div>
                <label className="label">Tailored Summary</label>
                <textarea
                  rows={4}
                  value={cv.summary || ''}
                  onChange={(e) => setCv({ ...cv, summary: e.target.value })}
                  className="input"
                />
              </div>

              <div>
                <label className="label">Skills (click × to remove)</label>
                <div className="flex flex-wrap gap-1.5">
                  {(cv.skills || []).map((skill, idx) => (
                    <span
                      key={`${skill}-${idx}`}
                      className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                    >
                      {skill}
                      <button
                        type="button"
                        onClick={() => removeSkill(idx)}
                        className="text-slate-400 hover:text-rose-500"
                      >
                        ×
                      </button>
                    </span>
                  ))}
                </div>
                <div className="mt-2 flex gap-2">
                  <input
                    type="text"
                    value={skillInput}
                    onChange={(e) => setSkillInput(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === 'Enter') {
                        e.preventDefault()
                        addSkill()
                      }
                    }}
                    placeholder="Add a skill from your profile..."
                    className="input py-2"
                  />
                  <button type="button" onClick={addSkill} className="btn-secondary shrink-0 px-3 py-2">
                    <Plus className="h-4 w-4" />
                  </button>
                </div>
              </div>

              {cv.experience?.length > 0 && (
                <div className="space-y-3">
                  <div className="label mb-0">Experience Bullets</div>
                  {cv.experience.map((exp, expIdx) => (
                    <div
                      key={expIdx}
                      className="rounded-xl border border-slate-200 bg-slate-50/50 p-3.5 dark:border-slate-800 dark:bg-slate-800/40"
                    >
                      <div className="text-xs font-semibold text-slate-800 dark:text-slate-100">
                        {exp.role} — {exp.company} ({exp.dates})
                      </div>
                      <div className="mt-2 space-y-2">
                        {(exp.bullets || []).map((bullet, bIdx) => (
                          <div key={bIdx} className="flex gap-2">
                            <textarea
                              rows={2}
                              value={bullet}
                              onChange={(e) => updateExperienceBullet(expIdx, bIdx, e.target.value)}
                              className="input py-1.5 text-xs"
                            />
                            <button
                              type="button"
                              onClick={() => removeExperienceBullet(expIdx, bIdx)}
                              className="self-start rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-500 dark:hover:bg-rose-950/50"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        ))}
                        <button
                          type="button"
                          onClick={() => addExperienceBullet(expIdx)}
                          className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:underline dark:text-brand-400"
                        >
                          <Plus className="h-3.5 w-3.5" /> Add bullet
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {cv.projects?.length > 0 && (
                <div className="space-y-3">
                  <div className="label mb-0">Project Bullets</div>
                  {cv.projects.map((proj, projIdx) => (
                    <div
                      key={projIdx}
                      className="rounded-xl border border-slate-200 bg-slate-50/50 p-3.5 dark:border-slate-800 dark:bg-slate-800/40"
                    >
                      <div className="text-xs font-semibold text-slate-800 dark:text-slate-100">
                        {proj.name} ({proj.dates})
                      </div>
                      <div className="mt-2 space-y-2">
                        {(proj.bullets || []).map((bullet, bIdx) => (
                          <div key={bIdx} className="flex gap-2">
                            <textarea
                              rows={2}
                              value={bullet}
                              onChange={(e) => updateProjectBullet(projIdx, bIdx, e.target.value)}
                              className="input py-1.5 text-xs"
                            />
                            <button
                              type="button"
                              onClick={() => removeProjectBullet(projIdx, bIdx)}
                              className="self-start rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-500 dark:hover:bg-rose-950/50"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        ))}
                        <button
                          type="button"
                          onClick={() => addProjectBullet(projIdx)}
                          className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:underline dark:text-brand-400"
                        >
                          <Plus className="h-3.5 w-3.5" /> Add bullet
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        {/* Right: Drafted Email */}
        <div className="card flex flex-col lg:col-span-5">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5 dark:border-slate-800">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-white">
              <Mail className="h-4 w-4 text-brand-600 dark:text-brand-400" />
              Drafted Email
            </div>
            <span
              className={`rounded-full px-2.5 py-0.5 text-[10px] font-medium ${
                emailStatus?.configured
                  ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                  : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'
              }`}
            >
              {emailStatus?.configured ? 'SMTP Ready' : 'Setup needed for direct send'}
            </span>
          </div>

          <div className="flex flex-1 flex-col gap-4 p-5">
            <div>
              <label className="label">To (HR / Recruiter Email)</label>
              <input
                type="email"
                value={email.to}
                onChange={(e) => setEmail({ ...email, to: e.target.value })}
                placeholder="hr@company.com"
                className="input"
              />
            </div>

            <div>
              <label className="label">Subject</label>
              <input
                type="text"
                value={email.subject}
                onChange={(e) => setEmail({ ...email, subject: e.target.value })}
                className="input"
              />
            </div>

            <div className="flex flex-1 flex-col">
              <label className="label">Body</label>
              <textarea
                rows={13}
                value={email.body}
                onChange={(e) => setEmail({ ...email, body: e.target.value })}
                className="input flex-1 resize-y leading-relaxed"
              />
            </div>

            <div className="rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs text-slate-600 dark:border-slate-700 dark:bg-slate-800/60 dark:text-slate-300">
              <span className="font-medium text-slate-800 dark:text-slate-100">
                Attachment:
              </span>{' '}
              {previewPdfFilename}
            </div>

            {googleFormUrl && (
              <div className="rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs text-slate-600 dark:border-slate-700 dark:bg-slate-800/60 dark:text-slate-300">
                <span className="font-medium text-slate-800 dark:text-slate-100">
                  Google Form:
                </span>{' '}
                <a
                  href={googleFormUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1 break-all text-brand-600 hover:underline dark:text-brand-400"
                >
                  {googleFormUrl}
                  <ExternalLink className="h-3 w-3 shrink-0" />
                </a>
              </div>
            )}

            <button
              type="button"
              onClick={handleSendClick}
              disabled={sending}
              className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 px-4 py-3 text-sm font-medium text-white shadow-sm transition hover:bg-emerald-700 focus:outline-none focus:ring-2 focus:ring-emerald-500/30 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {sending ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Sending Email with CV...
                </>
              ) : (
                <>
                  <Send className="h-4 w-4" />
                  Send Email with CV Attached
                </>
              )}
            </button>
          </div>
        </div>
      </div>

      {/* Confirmation modal before sending real email */}
      {showSendConfirm && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm"
          onClick={() => setShowSendConfirm(false)}
        >
          <div className="card w-full max-w-md p-6" onClick={(e) => e.stopPropagation()}>
            <h3 className="text-lg font-semibold text-slate-900 dark:text-white">
              Send this application email?
            </h3>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
              Your generated single-page CV PDF will be attached and sent directly from{' '}
              <strong>{emailStatus?.user}</strong>.
            </p>
            <div className="mt-4 space-y-2 rounded-xl bg-slate-50 p-3.5 text-xs dark:bg-slate-800/70">
              <div>
                <span className="text-slate-400">To:</span>{' '}
                <strong className="text-slate-800 dark:text-slate-100">{email.to}</strong>
              </div>
              <div>
                <span className="text-slate-400">Subject:</span>{' '}
                <span className="text-slate-800 dark:text-slate-100">{email.subject}</span>
              </div>
              <div>
                <span className="text-slate-400">Attachment:</span>{' '}
                <span className="text-slate-800 dark:text-slate-100">
                  {previewPdfFilename}
                </span>
              </div>
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowSendConfirm(false)}
                className="btn-secondary"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={handleConfirmSend}
                className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-emerald-700"
              >
                <Send className="h-4 w-4" />
                Confirm &amp; Send
              </button>
            </div>
          </div>
        </div>
      )}

      {/* SMTP Setup helper modal when backend/.env has no email credentials */}
      {showSmtpGuide && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-sm"
          onClick={() => setShowSmtpGuide(false)}
        >
          <div className="card w-full max-w-lg p-6" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-start justify-between gap-4">
              <div>
                <h3 className="text-lg font-semibold text-slate-900 dark:text-white">
                  Enable 1-Click Direct Email Sending
                </h3>
                <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                  Add your Gmail App Password once in <code className="text-[11px]">backend/.env</code> to send emails with the CV PDF attached straight from ApplyCraft.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setShowSmtpGuide(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <ol className="mt-4 list-decimal space-y-2 pl-5 text-xs text-slate-600 dark:text-slate-300">
              <li>
                Turn on 2-Step Verification in your Google Account and generate a 16-character App Password at{' '}
                <a
                  href="https://myaccount.google.com/apppasswords"
                  target="_blank"
                  rel="noreferrer"
                  className="font-medium text-brand-600 underline dark:text-brand-400"
                >
                  myaccount.google.com/apppasswords
                </a>
                .
              </li>
              <li>
                Create or open <code className="rounded bg-slate-100 px-1.5 py-0.5 dark:bg-slate-800">backend/.env</code> (copy from <code className="rounded bg-slate-100 px-1.5 py-0.5 dark:bg-slate-800">backend/.env.example</code>) and add:
              </li>
            </ol>

            <pre className="mt-2.5 overflow-x-auto rounded-xl bg-slate-900 p-3.5 text-[11px] leading-relaxed text-slate-100">{`SMTP_HOST=smtp.gmail.com
SMTP_PORT=465
SMTP_USER=yourgmail@gmail.com
SMTP_PASSWORD=your_16_char_app_password
SMTP_FROM_NAME=${cv.name || 'Your Name'}`}</pre>

            <p className="mt-2.5 text-[11px] text-slate-500 dark:text-slate-400">
              Restart <code className="rounded bg-slate-100 px-1 dark:bg-slate-800">uvicorn</code> (or refresh the page after saving <code className="rounded bg-slate-100 px-1 dark:bg-slate-800">.env</code>) and the button turns live.
            </p>

            <div className="mt-5 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-4 dark:border-slate-800">
              <div className="flex flex-wrap gap-2">
                <a
                  href={mailtoHref}
                  className="btn-secondary text-xs"
                >
                  <Mail className="h-3.5 w-3.5" />
                  Open in Mail App
                </a>
                <button
                  type="button"
                  onClick={handleDownloadPdf}
                  className="btn-secondary text-xs"
                >
                  <Download className="h-3.5 w-3.5" />
                  Download PDF
                </button>
              </div>
              <button
                type="button"
                onClick={() => setShowSmtpGuide(false)}
                className="btn-primary text-xs"
              >
                Got it
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
