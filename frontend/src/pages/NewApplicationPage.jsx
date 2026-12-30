import { useState } from 'react'
import { generateApplication, saveProfile, uploadAndParseCv } from '../api'
import ResultView from '../components/ResultView'
import { Field, FileButton, Notice, PageHeader } from '../components/ui'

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
  emailStatus,
  onProfileSaved,
  onApplicationSaved,
  onGoToHistory,
  onGoToProfile,
  onStartNew,
  sentNotice,
  onDismissSentNotice,
  onSent,
}) {
  const [sourceMode, setSourceMode] = useState('profile') // 'profile' | 'upload'
  const [uploadedCv, setUploadedCv] = useState(null) // { filename, profile, notice, mode }
  const [uploadingCv, setUploadingCv] = useState(false)
  const [dragActive, setDragActive] = useState(false)
  const [savingToProfile, setSavingToProfile] = useState(false)
  const [savedToProfile, setSavedToProfile] = useState(false)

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
      setError('Please upload a CV file first, or choose your saved profile.')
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
      onDismissSentNotice()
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
        onStartNew={onStartNew}
        onSent={onSent}
      />
    )
  }

  const fillExample = () => {
    handleJdChange(SAMPLE_JD)
    setHrEmail('careers@brightpathlabs.example')
    setGoogleFormUrl('https://forms.gle/example-application')
  }

  const describe = (cv) =>
    [
      [cv?.experience, 'job'],
      [cv?.projects, 'project'],
      [cv?.skills, 'skill'],
    ]
      .map(([items, noun]) => `${items?.length || 0} ${noun}${items?.length === 1 ? '' : 's'}`)
      .join(', ')

  return (
    <>
      {sentNotice && (
        <Notice tone="success" onDismiss={onDismissSentNotice} className="mb-6">
          Email sent to <strong>{sentNotice.to}</strong> with your CV attached.{' '}
          <button type="button" onClick={onGoToHistory} className="link">
            View in History
          </button>
          {sentNotice.warning && <p className="mt-1 text-warn">{sentNotice.warning}</p>}
        </Notice>
      )}

      <PageHeader title="New application">
        Paste a job post. You get a CV tailored to it and an email to review before anything is sent.
      </PageHeader>

      <form onSubmit={handleGenerate} className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_20rem] lg:gap-10">
        <div className="flex flex-col">
          <div className="mb-1.5 flex items-baseline justify-between gap-4">
            <label htmlFor="jd-input" className="text-sm font-medium">
              Job post
            </label>
            {!jobDescription && (
              <button type="button" onClick={fillExample} className="quiet">
                Use an example
              </button>
            )}
          </div>
          <textarea
            id="jd-input"
            required
            value={jobDescription}
            onChange={(e) => handleJdChange(e.target.value)}
            placeholder="Paste the full text, including any contact details"
            className="input min-h-[20rem] flex-1 resize-y p-4 lg:min-h-[32rem]"
          />
        </div>

        <div className="space-y-7">
          <fieldset>
            <legend className="mb-2 text-sm font-medium">CV to use</legend>
            <div className="divide-y divide-line rounded border border-line">
              <label className="flex cursor-pointer gap-3 p-3">
                <input
                  type="radio"
                  name="cv-source"
                  checked={sourceMode === 'profile'}
                  onChange={() => setSourceMode('profile')}
                  className="mt-1 accent-[rgb(var(--accent))]"
                />
                <span className="min-w-0">
                  <span className="block">Saved profile</span>
                  <span className="block text-sm text-muted">
                    {profile?.name ? describe(profile) : 'Not filled in yet'}
                  </span>
                </span>
              </label>
              <label className="flex cursor-pointer gap-3 p-3">
                <input
                  type="radio"
                  name="cv-source"
                  checked={sourceMode === 'upload'}
                  onChange={() => setSourceMode('upload')}
                  className="mt-1 accent-[rgb(var(--accent))]"
                />
                <span className="min-w-0">
                  <span className="block">Another CV file</span>
                  <span className="block text-sm text-muted">PDF, Word or text, up to 10 MB</span>
                </span>
              </label>
              {sourceMode === 'upload' && (
                <div
                  onDragOver={(e) => {
                    e.preventDefault()
                    setDragActive(true)
                  }}
                  onDragLeave={() => setDragActive(false)}
                  onDrop={handleDrop}
                  className={`p-3 text-sm ${dragActive ? 'bg-accent/10' : 'bg-canvas'}`}
                >
                  {uploadedCv ? (
                    <>
                      <p className="break-words font-medium">{uploadedCv.filename}</p>
                      <p className="mt-0.5 text-muted">
                        {uploadedCv.profile?.name || 'No name found'}: {describe(uploadedCv.profile)}
                      </p>
                      {uploadedCv.notice && <p className="mt-2 text-muted">{uploadedCv.notice}</p>}
                      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1">
                        <FileButton onFile={processCvFile} disabled={uploadingCv} className="link">
                          {uploadingCv ? 'Reading…' : 'Replace'}
                        </FileButton>
                        <button
                          type="button"
                          onClick={handleSaveUploadedToProfile}
                          disabled={savingToProfile || savedToProfile}
                          className="link"
                        >
                          {savedToProfile ? 'Saved to profile' : savingToProfile ? 'Saving…' : 'Save to profile'}
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setUploadedCv(null)
                            setSavedToProfile(false)
                          }}
                          className="quiet"
                        >
                          Remove
                        </button>
                      </div>
                    </>
                  ) : (
                    <div className="flex flex-wrap items-center gap-3">
                      <FileButton onFile={processCvFile} disabled={uploadingCv}>
                        {uploadingCv ? 'Reading CV…' : 'Choose file'}
                      </FileButton>
                      <span className="text-muted">or drop it here</span>
                    </div>
                  )}
                </div>
              )}
            </div>
            {sourceMode === 'profile' && missingSource && (
              <p className="mt-2 text-sm text-warn">
                Your profile needs at least a name.{' '}
                <button type="button" onClick={onGoToProfile} className="link">
                  Fill it in
                </button>
              </p>
            )}
          </fieldset>

          <Field
            label="Recruiter email"
            hint={emailAutoDetected && hrEmail ? 'Found in the job post' : 'Filled in for you if the post has one'}
          >
            <input
              type="email"
              value={hrEmail}
              onChange={(e) => {
                setHrEmail(e.target.value)
                setEmailAutoDetected(false)
              }}
              className="input"
            />
          </Field>
          <Field
            label="Google Form link (optional)"
            hint={formAutoDetected && googleFormUrl ? 'Found in the job post' : undefined}
          >
            <input
              type="url"
              value={googleFormUrl}
              onChange={(e) => {
                setGoogleFormUrl(e.target.value)
                setFormAutoDetected(false)
              }}
              className="input"
            />
          </Field>

          {error && <Notice tone="error">{error}</Notice>}

          <button
            type="submit"
            disabled={loading || uploadingCv || (sourceMode === 'profile' && missingSource)}
            className="btn btn-primary min-h-[2.75rem] w-full text-[15px]"
          >
            {loading ? 'Writing your CV and email…' : 'Write CV and email'}
          </button>
        </div>
      </form>
    </>
  )
}
