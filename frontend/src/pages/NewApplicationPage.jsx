import { useRef, useState } from 'react'
import {
  ArrowRight,
  Check,
  FileText,
  Link2,
  Loader2,
  Mail,
  ShieldCheck,
  Sparkles,
  Upload,
  UserCheck,
  X,
} from 'lucide-react'
import { generateApplication, saveProfile, uploadAndParseCv } from '../api'
import ResultView from '../components/ResultView'

const SAMPLE_JD = `Full-Stack Software Engineer — Brightpath Labs

Company: Brightpath Labs
Role: Full-Stack Software Engineer

About the role:
We are looking for a Full-Stack Software Engineer to help build our customer-facing analytics platform and internal workflow tools.

Requirements:
- Strong experience with Python and FastAPI for designing clean REST APIs
- Proficiency with React, TypeScript, and Tailwind CSS
- Experience with PostgreSQL, SQL query optimization, and Docker
- Familiarity with automated testing (pytest) and GitHub Actions CI/CD
- Bonus: Experience building monitoring dashboards or webhook integrations`

const EMAIL_RE = /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g
const FORM_URL_RE = /https?:\/\/(?:forms\.gle\/[A-Za-z0-9_-]+|docs\.google\.com\/forms\/[^\s)>\]]+)/i

function detectRecruiterEmail(text) {
  const matches = (text || '').match(EMAIL_RE)
  if (!matches || matches.length === 0) return ''
  const preferred = ['hr@', 'career', 'recruit', 'talent', 'hiring', 'jobs@', 'apply@', 'people@']
  for (const email of matches) {
    if (preferred.some((prefix) => email.toLowerCase().startsWith(prefix))) {
      return email
    }
  }
  return matches[0]
}

function detectGoogleFormUrl(text) {
  const match = (text || '').match(FORM_URL_RE)
  return match ? match[0].replace(/[.,;)]+$/, '') : ''
}

export default function NewApplicationPage({
  profile,
  aiStatus,
  emailStatus,
  onProfileSaved,
  onApplicationSaved,
  onGoToHistory,
  onGoToProfile,
}) {
  const [sourceMode, setSourceMode] = useState('profile') // 'profile' | 'upload'
  const [uploadedCv, setUploadedCv] = useState(null) // { filename, profile, notice, mode }
  const [uploadingCv, setUploadingCv] = useState(false)
  const [dragActive, setDragActive] = useState(false)
  const [savingToProfile, setSavingToProfile] = useState(false)
  const [savedToProfile, setSavedToProfile] = useState(false)
  const fileInputRef = useRef(null)

  const [jobDescription, setJobDescription] = useState('')
  const [hrEmail, setHrEmail] = useState('')
  const [googleFormUrl, setGoogleFormUrl] = useState('')
  const [emailAutoDetected, setEmailAutoDetected] = useState(false)
  const [formAutoDetected, setFormAutoDetected] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)

  const handleJdChange = (nextText) => {
    setJobDescription(nextText)
    const foundEmail = detectRecruiterEmail(nextText)
    if (foundEmail && (!hrEmail.trim() || emailAutoDetected)) {
      setHrEmail(foundEmail)
      setEmailAutoDetected(true)
    } else if (!foundEmail && emailAutoDetected) {
      setHrEmail('')
      setEmailAutoDetected(false)
    }

    const foundForm = detectGoogleFormUrl(nextText)
    if (foundForm && (!googleFormUrl.trim() || formAutoDetected)) {
      setGoogleFormUrl(foundForm)
      setFormAutoDetected(true)
    } else if (!foundForm && formAutoDetected) {
      setGoogleFormUrl('')
      setFormAutoDetected(false)
    }
  }

  const activeProfile = sourceMode === 'upload' && uploadedCv ? uploadedCv.profile : profile
  const missingSource =
    sourceMode === 'upload' ? !uploadedCv?.profile?.name?.trim() : !profile?.name?.trim()

  const processCvFile = async (file) => {
    if (!file) return
    setError('')
    setSavedToProfile(false)
    setUploadingCv(true)
    try {
      const parsed = await uploadAndParseCv(file)
      setUploadedCv(parsed)
      setSourceMode('upload')
    } catch (err) {
      setError(err.message || 'Could not read that CV file.')
    } finally {
      setUploadingCv(false)
    }
  }

  const handleFileChange = (e) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    processCvFile(file)
  }

  const handleDrop = (e) => {
    e.preventDefault()
    setDragActive(false)
    const file = e.dataTransfer.files?.[0]
    processCvFile(file)
  }

  const handleSaveUploadedToProfile = async () => {
    if (!uploadedCv?.profile) return
    setError('')
    setSavingToProfile(true)
    try {
      const saved = await saveProfile({
        ...uploadedCv.profile,
        photo_url: uploadedCv.profile.photo_url || profile?.photo_url || '',
      })
      onProfileSaved?.(saved)
      setSavedToProfile(true)
    } catch (err) {
      setError(err.message || 'Could not save uploaded CV to profile.')
    } finally {
      setSavingToProfile(false)
    }
  }

  const handleGenerate = async (e) => {
    e.preventDefault()
    if (sourceMode === 'upload' && !uploadedCv) {
      setError('Please upload a CV file first, or switch back to "Use Saved Profile".')
      return
    }
    if (jobDescription.trim().length < 10) {
      setError('Please paste a job description (at least 10 characters).')
      return
    }
    setError('')
    setLoading(true)
    try {
      const payload = {
        job_description: jobDescription.trim(),
        hr_email: hrEmail.trim(),
        google_form_url: googleFormUrl.trim(),
      }
      if (sourceMode === 'upload' && uploadedCv?.profile) {
        payload.cv_profile = uploadedCv.profile
      }
      const data = await generateApplication(payload)
      setResult(data)
    } catch (err) {
      setError(err.message || 'Failed to generate application.')
    } finally {
      setLoading(false)
    }
  }

  if (result) {
    return (
      <ResultView
        initialResult={result}
        jobDescription={jobDescription}
        hrEmail={hrEmail || result.detected_hr_email || ''}
        googleFormUrl={googleFormUrl || result.detected_google_form_url || ''}
        emailStatus={emailStatus}
        onBack={() => setResult(null)}
        onSaved={onApplicationSaved}
        onGoToHistory={onGoToHistory}
      />
    )
  }

  return (
    <div className="space-y-6">
      <div className="card p-6 sm:p-8">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div>
            <h2 className="text-xl font-semibold tracking-tight text-slate-900 dark:text-white">
              New Application
            </h2>
            <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
              Use your saved profile or upload a CV file, paste the job description, and we will tailor your CV and draft an email using only your real details.
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              setJobDescription(SAMPLE_JD)
              setHrEmail('careers@brightpathlabs.example')
              setGoogleFormUrl('https://forms.gle/example-application')
            }}
            className="btn-secondary shrink-0 text-xs"
          >
            Fill sample JD
          </button>
        </div>

        {/* CV source switcher */}
        <div className="mt-6 rounded-2xl border border-slate-200/80 bg-slate-50/70 p-4 sm:p-5 dark:border-slate-800 dark:bg-slate-800/40">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <div className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                CV Source
              </div>
              <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                Choose whether to tailor from your saved profile or directly from an uploaded CV.
              </p>
            </div>
            <div className="inline-flex rounded-xl bg-white p-1 shadow-sm ring-1 ring-slate-200/80 dark:bg-slate-900 dark:ring-slate-700">
              <button
                type="button"
                onClick={() => setSourceMode('profile')}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                  sourceMode === 'profile'
                    ? 'bg-brand-600 text-white shadow-sm dark:bg-brand-500'
                    : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'
                }`}
              >
                <UserCheck className="h-3.5 w-3.5" />
                Saved Profile
              </button>
              <button
                type="button"
                onClick={() => setSourceMode('upload')}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                  sourceMode === 'upload'
                    ? 'bg-brand-600 text-white shadow-sm dark:bg-brand-500'
                    : 'text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white'
                }`}
              >
                <Upload className="h-3.5 w-3.5" />
                Upload CV
              </button>
            </div>
          </div>

          {sourceMode === 'upload' && (
            <div className="mt-4">
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.docx,.txt,.md"
                onChange={handleFileChange}
                className="hidden"
              />

              {!uploadedCv ? (
                <div
                  role="button"
                  tabIndex={0}
                  onClick={() => fileInputRef.current?.click()}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault()
                      fileInputRef.current?.click()
                    }
                  }}
                  onDragOver={(e) => {
                    e.preventDefault()
                    setDragActive(true)
                  }}
                  onDragLeave={() => setDragActive(false)}
                  onDrop={handleDrop}
                  className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-6 py-8 text-center transition ${
                    dragActive
                      ? 'border-brand-500 bg-brand-50/70 dark:border-brand-400 dark:bg-brand-950/30'
                      : 'border-slate-300 bg-white hover:border-brand-400 hover:bg-brand-50/30 dark:border-slate-700 dark:bg-slate-900/70 dark:hover:border-brand-500'
                  }`}
                >
                  {uploadingCv ? (
                    <>
                      <Loader2 className="h-7 w-7 animate-spin text-brand-600 dark:text-brand-400" />
                      <p className="mt-2.5 text-sm font-medium text-slate-800 dark:text-slate-100">
                        Extracting data from your CV...
                      </p>
                    </>
                  ) : (
                    <>
                      <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-brand-50 text-brand-600 dark:bg-brand-950/60 dark:text-brand-300">
                        <Upload className="h-5 w-5" />
                      </div>
                      <p className="mt-3 text-sm font-medium text-slate-800 dark:text-slate-100">
                        Click to upload your CV or drag and drop
                      </p>
                      <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                        Supports PDF, DOCX, TXT, or MD (up to 10 MB)
                      </p>
                    </>
                  )}
                </div>
              ) : (
                <div className="rounded-xl border border-emerald-200 bg-white p-4 dark:border-emerald-800/60 dark:bg-slate-900">
                  <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
                    <div className="flex items-start gap-3">
                      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600 dark:bg-emerald-950/60 dark:text-emerald-300">
                        <FileText className="h-5 w-5" />
                      </div>
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-sm font-semibold text-slate-900 dark:text-white">
                            {uploadedCv.filename}
                          </span>
                          <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                            Ready to tailor
                          </span>
                        </div>
                        <p className="mt-0.5 text-xs text-slate-600 dark:text-slate-300">
                          Extracted: <strong>{uploadedCv.profile?.name || 'Name not detected'}</strong> ·{' '}
                          {uploadedCv.profile?.experience?.length || 0} roles ·{' '}
                          {uploadedCv.profile?.projects?.length || 0} projects ·{' '}
                          {uploadedCv.profile?.skills?.length || 0} skills ·{' '}
                          {uploadedCv.profile?.education?.length || 0} education
                        </p>
                        {uploadedCv.profile?.skills?.length > 0 && (
                          <div className="mt-2 flex flex-wrap gap-1">
                            {uploadedCv.profile.skills.slice(0, 8).map((skill, idx) => (
                              <span
                                key={`${skill}-${idx}`}
                                className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
                              >
                                {skill}
                              </span>
                            ))}
                            {uploadedCv.profile.skills.length > 8 && (
                              <span className="px-1.5 py-0.5 text-[11px] text-slate-400">
                                +{uploadedCv.profile.skills.length - 8} more
                              </span>
                            )}
                          </div>
                        )}
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        onClick={handleSaveUploadedToProfile}
                        disabled={savingToProfile || savedToProfile}
                        className="btn-secondary px-3 py-1.5 text-xs"
                      >
                        {savingToProfile ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : savedToProfile ? (
                          <Check className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
                        ) : (
                          <UserCheck className="h-3.5 w-3.5" />
                        )}
                        {savedToProfile ? 'Saved to Profile' : 'Save to Profile'}
                      </button>
                      <button
                        type="button"
                        onClick={() => fileInputRef.current?.click()}
                        className="btn-secondary px-3 py-1.5 text-xs"
                      >
                        Replace
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setUploadedCv(null)
                          setSavedToProfile(false)
                        }}
                        title="Remove uploaded CV"
                        className="rounded-lg p-1.5 text-slate-400 transition hover:bg-rose-50 hover:text-rose-500 dark:hover:bg-rose-950/50"
                      >
                        <X className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                  {uploadedCv.notice && (
                    <p className="mt-2.5 border-t border-slate-100 pt-2 text-[11px] text-slate-500 dark:border-slate-800 dark:text-slate-400">
                      {uploadedCv.notice}
                    </p>
                  )}
                </div>
              )}
            </div>
          )}
        </div>

        {sourceMode === 'profile' && missingSource && (
          <div className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800 dark:border-amber-800/50 dark:bg-amber-950/40 dark:text-amber-200">
            <span>Add your details on the Profile page or switch to Upload CV above.</span>
            <button type="button" onClick={onGoToProfile} className="font-semibold underline">
              Go to Profile
            </button>
          </div>
        )}

        <form onSubmit={handleGenerate} className="mt-6 space-y-5">
          <div>
            <label htmlFor="jd-input" className="label">
              Job Description *
            </label>
            <textarea
              id="jd-input"
              rows={10}
              required
              value={jobDescription}
              onChange={(e) => handleJdChange(e.target.value)}
              placeholder="Paste the full job posting here — recruiter email and Google Form links are auto-detected automatically..."
              className="input resize-y leading-relaxed"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <div className="mb-1.5 flex items-center justify-between gap-2">
                <label htmlFor="hr-email" className="label mb-0">
                  HR / Recruiter Email
                </label>
                {emailAutoDetected && hrEmail && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-medium text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                    <Check className="h-2.5 w-2.5" /> Auto-detected
                  </span>
                )}
              </div>
              <div className="relative">
                <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  id="hr-email"
                  type="email"
                  value={hrEmail}
                  onChange={(e) => {
                    setHrEmail(e.target.value)
                    setEmailAutoDetected(false)
                  }}
                  placeholder="Auto-filled from job description (or enter manually)"
                  className="input pl-10"
                />
              </div>
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between gap-2">
                <label htmlFor="form-url" className="label mb-0">
                  Google Form Link
                </label>
                {formAutoDetected && googleFormUrl && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-medium text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                    <Check className="h-2.5 w-2.5" /> Auto-detected
                  </span>
                )}
              </div>
              <div className="relative">
                <Link2 className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  id="form-url"
                  type="url"
                  value={googleFormUrl}
                  onChange={(e) => {
                    setGoogleFormUrl(e.target.value)
                    setFormAutoDetected(false)
                  }}
                  placeholder="https://forms.gle/..."
                  className="input pl-10"
                />
              </div>
              <p className="mt-1 text-[11px] text-slate-400 dark:text-slate-500">
                Auto-detected from the job description when present.
              </p>
            </div>
          </div>

          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700 dark:border-rose-800/50 dark:bg-rose-950/40 dark:text-rose-300">
              {error}
            </div>
          )}

          <div className="flex flex-col-reverse items-stretch justify-between gap-3 border-t border-slate-100 pt-5 sm:flex-row sm:items-center dark:border-slate-800">
            <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
              <ShieldCheck className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
              <span>
                Strictly grounded in your {sourceMode === 'upload' ? 'uploaded CV' : 'profile'} — never invents skills or experience.
              </span>
            </div>
            <button
              type="submit"
              disabled={loading || uploadingCv || (sourceMode === 'profile' && missingSource)}
              className="btn-primary px-6 py-3"
            >
              {loading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Generating...
                </>
              ) : (
                <>
                  <Sparkles className="h-4 w-4" />
                  Generate
                  <ArrowRight className="h-4 w-4" />
                </>
              )}
            </button>
          </div>
        </form>
      </div>

      {/* Info cards */}
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="card p-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-white">
            <UserCheck className="h-4 w-4 text-brand-600 dark:text-brand-400" />
            Active Source
          </div>
          <p className="mt-1.5 text-xs text-slate-500 dark:text-slate-400">
            {sourceMode === 'upload' && uploadedCv
              ? `Uploaded: ${uploadedCv.filename}`
              : `Saved profile: ${activeProfile?.name || '—'}`}{' '}
            · {activeProfile?.experience?.length || 0} roles ·{' '}
            {activeProfile?.projects?.length || 0} projects ·{' '}
            {activeProfile?.skills?.length || 0} skills.
          </p>
        </div>

        <div className="card p-4">
          <div className="text-sm font-semibold text-slate-900 dark:text-white">
            Tailoring Mode
          </div>
          <p className="mt-1.5 text-xs text-slate-500 dark:text-slate-400">
            {aiStatus?.configured
              ? `Using ${aiStatus.provider} (${aiStatus.model}) from backend/.env.`
              : 'Local keyword tailoring active. Add GEMINI_API_KEY or OPENAI_API_KEY to backend/.env for AI rewording.'}
          </p>
        </div>

        <div className="card p-4">
          <div className="text-sm font-semibold text-slate-900 dark:text-white">
            Direct Email Sending
          </div>
          <p className="mt-1.5 text-xs text-slate-500 dark:text-slate-400">
            {emailStatus?.configured
              ? `Ready to send with CV attached from ${emailStatus.user}.`
              : 'Review & copy or open in Mail app right now. Add SMTP_USER & SMTP_PASSWORD to backend/.env for 1-click direct send.'}
          </p>
        </div>
      </div>
    </div>
  )
}
