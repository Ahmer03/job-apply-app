import { useEffect, useRef, useState } from 'react'
import {
  Award,
  Briefcase,
  Check,
  Edit3,
  ExternalLink,
  FolderGit2,
  GraduationCap,
  Loader2,
  Plus,
  Save,
  Sparkles,
  Trash2,
  Upload,
  X,
} from 'lucide-react'
import { saveProfile, uploadAndParseCv } from '../api'
import ProfileHeader from '../components/ProfileHeader'

function cloneProfile(p) {
  return JSON.parse(
    JSON.stringify(
      p || {
        name: '',
        title: '',
        email: '',
        phone: '',
        location: '',
        photo_url: '',
        links: [],
        summary: '',
        education: [],
        experience: [],
        projects: [],
        skills: [],
        certifications: [],
      }
    )
  )
}

export default function ProfilePage({ profile, onProfileSaved, onGoToApply }) {
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(() => cloneProfile(profile))
  const [skillInput, setSkillInput] = useState('')
  const [saving, setSaving] = useState(false)
  const [parsingCv, setParsingCv] = useState(false)
  const [cvNotice, setCvNotice] = useState('')
  const [savedNotice, setSavedNotice] = useState(false)
  const [error, setError] = useState('')
  const fileInputRef = useRef(null)

  useEffect(() => {
    setDraft(cloneProfile(profile))
  }, [profile])

  const handleCvUpload = async (e) => {
    const file = e.target.files?.[0]
    e.target.value = ''
    if (!file) return
    setError('')
    setCvNotice('')
    setParsingCv(true)
    try {
      const parsed = await uploadAndParseCv(file)
      const extracted = cloneProfile(parsed.profile)
      if (!extracted.photo_url && profile?.photo_url) {
        extracted.photo_url = profile.photo_url
      }
      setDraft(extracted)
      setCvNotice(
        parsed.notice || `Extracted details from "${file.name}". Review below and click Save Profile.`
      )
      setEditing(true)
    } catch (err) {
      setError(err.message || 'Could not parse the uploaded CV file.')
    } finally {
      setParsingCv(false)
    }
  }

  const handleSave = async (e) => {
    e.preventDefault()
    setError('')
    setSaving(true)
    try {
      const cleaned = {
        ...draft,
        experience: (draft.experience || []).map((exp) => ({
          ...exp,
          bullets: (exp.bullets || []).map((b) => b.trim()).filter(Boolean),
        })),
        projects: (draft.projects || []).map((proj) => ({
          ...proj,
          bullets: (proj.bullets || []).map((b) => b.trim()).filter(Boolean),
        })),
      }
      const updated = await saveProfile(cleaned)
      onProfileSaved(updated)
      setEditing(false)
      setCvNotice('')
      setSavedNotice(true)
      setTimeout(() => setSavedNotice(false), 2600)
    } catch (err) {
      setError(err.message || 'Could not save profile.')
    } finally {
      setSaving(false)
    }
  }

  const addSkill = () => {
    const val = skillInput.trim()
    if (!val) return
    if (!(draft.skills || []).includes(val)) {
      setDraft({ ...draft, skills: [...(draft.skills || []), val] })
    }
    setSkillInput('')
  }

  const updateListItem = (field, idx, patch) => {
    const next = [...(draft[field] || [])]
    next[idx] = { ...next[idx], ...patch }
    setDraft({ ...draft, [field]: next })
  }

  const removeListItem = (field, idx) => {
    setDraft({ ...draft, [field]: (draft[field] || []).filter((_, i) => i !== idx) })
  }

  if (!editing) {
    return (
      <div className="space-y-6">
        <ProfileHeader
          profile={profile}
          actions={
            <>
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.docx,.txt,.md"
                onChange={handleCvUpload}
                className="hidden"
              />
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                disabled={parsingCv}
                className="btn-secondary"
              >
                {parsingCv ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Upload className="h-4 w-4" />
                )}
                {parsingCv ? 'Reading CV...' : 'Upload CV'}
              </button>
              <button
                type="button"
                onClick={() => {
                  setDraft(cloneProfile(profile))
                  setCvNotice('')
                  setEditing(true)
                }}
                className="btn-secondary"
              >
                <Edit3 className="h-4 w-4" />
                Edit Profile
              </button>
              <button type="button" onClick={onGoToApply} className="btn-primary">
                <Sparkles className="h-4 w-4" />
                New Application
              </button>
            </>
          }
        />

        {error && (
          <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700 dark:border-rose-800/50 dark:bg-rose-950/40 dark:text-rose-300">
            {error}
          </div>
        )}

        {savedNotice && (
          <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800 dark:border-emerald-800/60 dark:bg-emerald-950/40 dark:text-emerald-200">
            <Check className="h-4 w-4" />
            Profile saved to <code className="text-xs">data/profile.json</code>.
          </div>
        )}

        <div className="grid gap-6 lg:grid-cols-12">
          {/* Main column */}
          <div className="space-y-6 lg:col-span-8">
            {/* Summary */}
            <section className="card p-6">
              <h2 className="text-base font-semibold text-slate-900 dark:text-white">About</h2>
              <p className="mt-2.5 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
                {profile?.summary || 'Add a concise professional summary to introduce yourself.'}
              </p>
            </section>

            {/* Experience */}
            <section className="card p-6">
              <div className="flex items-center gap-2">
                <Briefcase className="h-4 w-4 text-brand-600 dark:text-brand-400" />
                <h2 className="text-base font-semibold text-slate-900 dark:text-white">
                  Experience
                </h2>
              </div>
              {profile?.experience?.length ? (
                <div className="mt-4 divide-y divide-slate-100 dark:divide-slate-800">
                  {profile.experience.map((exp, idx) => (
                    <div key={idx} className={idx > 0 ? 'pt-5' : ''}>
                      <div className="flex flex-wrap items-baseline justify-between gap-x-4">
                        <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
                          {exp.role}
                        </h3>
                        <span className="text-xs text-slate-500 dark:text-slate-400">
                          {exp.dates}
                        </span>
                      </div>
                      <p className="text-xs font-medium text-brand-600 dark:text-brand-400">
                        {exp.company}
                        {exp.location ? ` · ${exp.location}` : ''}
                      </p>
                      {exp.bullets?.length > 0 && (
                        <ul className="mt-2 space-y-1.5 pl-4 text-sm text-slate-600 list-disc dark:text-slate-300">
                          {exp.bullets.map((b, i) => (
                            <li key={i} className="leading-relaxed">
                              {b}
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="mt-3 text-sm text-slate-400">No experience added yet.</p>
              )}
            </section>

            {/* Projects */}
            <section className="card p-6">
              <div className="flex items-center gap-2">
                <FolderGit2 className="h-4 w-4 text-brand-600 dark:text-brand-400" />
                <h2 className="text-base font-semibold text-slate-900 dark:text-white">Projects</h2>
              </div>
              {profile?.projects?.length ? (
                <div className="mt-4 space-y-4">
                  {profile.projects.map((proj, idx) => (
                    <div
                      key={idx}
                      className="rounded-xl border border-slate-100 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-800/40"
                    >
                      <div className="flex flex-wrap items-baseline justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
                            {proj.name}
                          </h3>
                          {proj.link && (
                            <a
                              href={proj.link}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 text-xs text-brand-600 hover:underline dark:text-brand-400"
                            >
                              Link <ExternalLink className="h-3 w-3" />
                            </a>
                          )}
                        </div>
                        <span className="text-xs text-slate-500 dark:text-slate-400">
                          {proj.dates}
                        </span>
                      </div>
                      {proj.tech && (
                        <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                          {proj.tech}
                        </p>
                      )}
                      {proj.bullets?.length > 0 && (
                        <ul className="mt-2 space-y-1 pl-4 text-sm text-slate-600 list-disc dark:text-slate-300">
                          {proj.bullets.map((b, i) => (
                            <li key={i}>{b}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="mt-3 text-sm text-slate-400">No projects added yet.</p>
              )}
            </section>
          </div>

          {/* Side column */}
          <div className="space-y-6 lg:col-span-4">
            {/* Skills */}
            <section className="card p-6">
              <h2 className="text-base font-semibold text-slate-900 dark:text-white">Skills</h2>
              {profile?.skills?.length ? (
                <div className="mt-3 flex flex-wrap gap-2">
                  {profile.skills.map((skill, idx) => (
                    <span
                      key={`${skill}-${idx}`}
                      className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                    >
                      {skill}
                    </span>
                  ))}
                </div>
              ) : (
                <p className="mt-3 text-sm text-slate-400">No skills added yet.</p>
              )}
            </section>

            {/* Education */}
            <section className="card p-6">
              <div className="flex items-center gap-2">
                <GraduationCap className="h-4 w-4 text-brand-600 dark:text-brand-400" />
                <h2 className="text-base font-semibold text-slate-900 dark:text-white">
                  Education
                </h2>
              </div>
              {profile?.education?.length ? (
                <div className="mt-4 space-y-4">
                  {profile.education.map((edu, idx) => (
                    <div key={idx}>
                      <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
                        {edu.degree}
                      </h3>
                      <p className="text-xs font-medium text-brand-600 dark:text-brand-400">
                        {edu.school}
                      </p>
                      <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                        {[edu.dates, edu.location].filter(Boolean).join(' · ')}
                      </p>
                      {edu.details && (
                        <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                          {edu.details}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              ) : (
                <p className="mt-3 text-sm text-slate-400">No education added yet.</p>
              )}
            </section>

            {/* Certifications */}
            <section className="card p-6">
              <div className="flex items-center gap-2">
                <Award className="h-4 w-4 text-brand-600 dark:text-brand-400" />
                <h2 className="text-base font-semibold text-slate-900 dark:text-white">
                  Certifications
                </h2>
              </div>
              {profile?.certifications?.length ? (
                <div className="mt-4 space-y-3">
                  {profile.certifications.map((cert, idx) => (
                    <div key={idx}>
                      <div className="text-sm font-medium text-slate-900 dark:text-white">
                        {cert.name}
                      </div>
                      <div className="text-xs text-slate-500 dark:text-slate-400">
                        {[cert.issuer, cert.date].filter(Boolean).join(' · ')}
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="mt-3 text-sm text-slate-400">No certifications added yet.</p>
              )}
            </section>
          </div>
        </div>
      </div>
    )
  }

  // Edit form view
  return (
    <form onSubmit={handleSave} className="space-y-6">
      <div className="card flex flex-wrap items-center justify-between gap-3 p-5">
        <div>
          <h2 className="text-lg font-semibold text-slate-900 dark:text-white">Edit Profile</h2>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Everything saved here goes to <code className="text-[11px]">data/profile.json</code> and
            acts as the single source of truth for your CVs.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.docx,.txt,.md"
            onChange={handleCvUpload}
            className="hidden"
          />
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            disabled={parsingCv}
            className="btn-secondary"
          >
            {parsingCv ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Upload className="h-4 w-4" />
            )}
            {parsingCv ? 'Reading CV...' : 'Import CV'}
          </button>
          <button
            type="button"
            onClick={() => {
              setDraft(cloneProfile(profile))
              setCvNotice('')
              setEditing(false)
            }}
            className="btn-secondary"
          >
            <X className="h-4 w-4" />
            Cancel
          </button>
          <button type="submit" disabled={saving} className="btn-primary">
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
            Save Profile
          </button>
        </div>
      </div>

      {cvNotice && (
        <div className="rounded-xl border border-brand-200 bg-brand-50/70 px-4 py-3 text-sm text-brand-800 dark:border-brand-800/60 dark:bg-brand-950/40 dark:text-brand-200">
          {cvNotice} Review the extracted details below and click <strong>Save Profile</strong> to keep them.
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700 dark:border-rose-800/50 dark:bg-rose-950/40 dark:text-rose-300">
          {error}
        </div>
      )}

      {/* Basic Details */}
      <section className="card p-6 space-y-4">
        <h3 className="text-base font-semibold text-slate-900 dark:text-white">Basic Details</h3>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="label">Full Name *</label>
            <input
              type="text"
              required
              value={draft.name}
              onChange={(e) => setDraft({ ...draft, name: e.target.value })}
              className="input"
              placeholder="Jane Doe"
            />
          </div>
          <div>
            <label className="label">Headline / Title</label>
            <input
              type="text"
              value={draft.title}
              onChange={(e) => setDraft({ ...draft, title: e.target.value })}
              className="input"
              placeholder="Software Engineer"
            />
          </div>
          <div>
            <label className="label">Email</label>
            <input
              type="email"
              value={draft.email}
              onChange={(e) => setDraft({ ...draft, email: e.target.value })}
              className="input"
              placeholder="jane@example.com"
            />
          </div>
          <div>
            <label className="label">Phone</label>
            <input
              type="text"
              value={draft.phone}
              onChange={(e) => setDraft({ ...draft, phone: e.target.value })}
              className="input"
              placeholder="+1 (555) 123-4567"
            />
          </div>
          <div>
            <label className="label">Location</label>
            <input
              type="text"
              value={draft.location}
              onChange={(e) => setDraft({ ...draft, location: e.target.value })}
              className="input"
              placeholder="City, Country"
            />
          </div>
          <div>
            <label className="label">Photo URL (optional)</label>
            <input
              type="url"
              value={draft.photo_url || ''}
              onChange={(e) => setDraft({ ...draft, photo_url: e.target.value })}
              className="input"
              placeholder="https://... (leave blank for initials)"
            />
          </div>
        </div>

        <div>
          <label className="label">Summary</label>
          <textarea
            rows={4}
            value={draft.summary}
            onChange={(e) => setDraft({ ...draft, summary: e.target.value })}
            className="input"
            placeholder="A concise overview of your background and strengths..."
          />
        </div>
      </section>

      {/* Links */}
      <section className="card p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-base font-semibold text-slate-900 dark:text-white">Links</h3>
          <button
            type="button"
            onClick={() =>
              setDraft({ ...draft, links: [...(draft.links || []), { label: '', url: '' }] })
            }
            className="btn-secondary px-3 py-1.5 text-xs"
          >
            <Plus className="h-3.5 w-3.5" /> Add Link
          </button>
        </div>
        <div className="space-y-3">
          {(draft.links || []).map((link, idx) => (
            <div key={idx} className="grid gap-2 sm:grid-cols-[180px_1fr_auto]">
              <input
                type="text"
                placeholder="Label (e.g. LinkedIn)"
                value={link.label}
                onChange={(e) => updateListItem('links', idx, { label: e.target.value })}
                className="input py-2"
              />
              <input
                type="text"
                placeholder="https://..."
                value={link.url}
                onChange={(e) => updateListItem('links', idx, { url: e.target.value })}
                className="input py-2"
              />
              <button
                type="button"
                onClick={() => removeListItem('links', idx)}
                className="btn-secondary px-2.5 py-2 text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/50"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      </section>

      {/* Skills */}
      <section className="card p-6 space-y-4">
        <h3 className="text-base font-semibold text-slate-900 dark:text-white">Skills</h3>
        <div className="flex flex-wrap gap-2">
          {(draft.skills || []).map((skill, idx) => (
            <span
              key={`${skill}-${idx}`}
              className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
            >
              {skill}
              <button
                type="button"
                onClick={() =>
                  setDraft({ ...draft, skills: draft.skills.filter((_, i) => i !== idx) })
                }
                className="text-slate-400 hover:text-rose-500"
              >
                ×
              </button>
            </span>
          ))}
        </div>
        <div className="flex gap-2">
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
            placeholder="Type a skill and press Enter..."
            className="input"
          />
          <button type="button" onClick={addSkill} className="btn-secondary shrink-0">
            <Plus className="h-4 w-4" /> Add
          </button>
        </div>
      </section>

      {/* Experience */}
      <section className="card p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-base font-semibold text-slate-900 dark:text-white">Experience</h3>
          <button
            type="button"
            onClick={() =>
              setDraft({
                ...draft,
                experience: [
                  ...(draft.experience || []),
                  { role: '', company: '', location: '', dates: '', bullets: [''] },
                ],
              })
            }
            className="btn-secondary px-3 py-1.5 text-xs"
          >
            <Plus className="h-3.5 w-3.5" /> Add Experience
          </button>
        </div>
        <div className="space-y-4">
          {(draft.experience || []).map((exp, idx) => (
            <div
              key={idx}
              className="rounded-xl border border-slate-200 bg-slate-50/50 p-4 space-y-3 dark:border-slate-800 dark:bg-slate-800/40"
            >
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={() => removeListItem('experience', idx)}
                  className="text-xs font-medium text-rose-500 hover:underline"
                >
                  Remove role
                </button>
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <input
                  type="text"
                  placeholder="Role / Title"
                  value={exp.role}
                  onChange={(e) => updateListItem('experience', idx, { role: e.target.value })}
                  className="input py-2"
                />
                <input
                  type="text"
                  placeholder="Company"
                  value={exp.company}
                  onChange={(e) => updateListItem('experience', idx, { company: e.target.value })}
                  className="input py-2"
                />
                <input
                  type="text"
                  placeholder="Location"
                  value={exp.location}
                  onChange={(e) => updateListItem('experience', idx, { location: e.target.value })}
                  className="input py-2"
                />
                <input
                  type="text"
                  placeholder="Dates (e.g. 2022 - Present)"
                  value={exp.dates}
                  onChange={(e) => updateListItem('experience', idx, { dates: e.target.value })}
                  className="input py-2"
                />
              </div>
              <div>
                <label className="label">Highlights (one per line)</label>
                <textarea
                  rows={4}
                  value={(exp.bullets || []).join('\n')}
                  onChange={(e) =>
                    updateListItem('experience', idx, { bullets: e.target.value.split('\n') })
                  }
                  placeholder="Write one achievement bullet per line..."
                  className="input text-xs leading-relaxed"
                />
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Projects */}
      <section className="card p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-base font-semibold text-slate-900 dark:text-white">Projects</h3>
          <button
            type="button"
            onClick={() =>
              setDraft({
                ...draft,
                projects: [
                  ...(draft.projects || []),
                  { name: '', tech: '', dates: '', link: '', bullets: [''] },
                ],
              })
            }
            className="btn-secondary px-3 py-1.5 text-xs"
          >
            <Plus className="h-3.5 w-3.5" /> Add Project
          </button>
        </div>
        <div className="space-y-4">
          {(draft.projects || []).map((proj, idx) => (
            <div
              key={idx}
              className="rounded-xl border border-slate-200 bg-slate-50/50 p-4 space-y-3 dark:border-slate-800 dark:bg-slate-800/40"
            >
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={() => removeListItem('projects', idx)}
                  className="text-xs font-medium text-rose-500 hover:underline"
                >
                  Remove project
                </button>
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <input
                  type="text"
                  placeholder="Project Name"
                  value={proj.name}
                  onChange={(e) => updateListItem('projects', idx, { name: e.target.value })}
                  className="input py-2"
                />
                <input
                  type="text"
                  placeholder="Technologies used"
                  value={proj.tech}
                  onChange={(e) => updateListItem('projects', idx, { tech: e.target.value })}
                  className="input py-2"
                />
                <input
                  type="text"
                  placeholder="Year / Dates"
                  value={proj.dates}
                  onChange={(e) => updateListItem('projects', idx, { dates: e.target.value })}
                  className="input py-2"
                />
                <input
                  type="text"
                  placeholder="Project URL (optional)"
                  value={proj.link}
                  onChange={(e) => updateListItem('projects', idx, { link: e.target.value })}
                  className="input py-2"
                />
              </div>
              <div>
                <label className="label">Highlights (one per line)</label>
                <textarea
                  rows={3}
                  value={(proj.bullets || []).join('\n')}
                  onChange={(e) =>
                    updateListItem('projects', idx, { bullets: e.target.value.split('\n') })
                  }
                  className="input text-xs leading-relaxed"
                />
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Education */}
      <section className="card p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-base font-semibold text-slate-900 dark:text-white">Education</h3>
          <button
            type="button"
            onClick={() =>
              setDraft({
                ...draft,
                education: [
                  ...(draft.education || []),
                  { school: '', degree: '', dates: '', location: '', details: '' },
                ],
              })
            }
            className="btn-secondary px-3 py-1.5 text-xs"
          >
            <Plus className="h-3.5 w-3.5" /> Add Education
          </button>
        </div>
        <div className="space-y-4">
          {(draft.education || []).map((edu, idx) => (
            <div
              key={idx}
              className="rounded-xl border border-slate-200 bg-slate-50/50 p-4 space-y-3 dark:border-slate-800 dark:bg-slate-800/40"
            >
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={() => removeListItem('education', idx)}
                  className="text-xs font-medium text-rose-500 hover:underline"
                >
                  Remove
                </button>
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <input
                  type="text"
                  placeholder="School / University"
                  value={edu.school}
                  onChange={(e) => updateListItem('education', idx, { school: e.target.value })}
                  className="input py-2"
                />
                <input
                  type="text"
                  placeholder="Degree"
                  value={edu.degree}
                  onChange={(e) => updateListItem('education', idx, { degree: e.target.value })}
                  className="input py-2"
                />
                <input
                  type="text"
                  placeholder="Dates"
                  value={edu.dates}
                  onChange={(e) => updateListItem('education', idx, { dates: e.target.value })}
                  className="input py-2"
                />
                <input
                  type="text"
                  placeholder="Location"
                  value={edu.location}
                  onChange={(e) => updateListItem('education', idx, { location: e.target.value })}
                  className="input py-2"
                />
              </div>
              <input
                type="text"
                placeholder="Details (GPA, coursework, honors...)"
                value={edu.details}
                onChange={(e) => updateListItem('education', idx, { details: e.target.value })}
                className="input py-2"
              />
            </div>
          ))}
        </div>
      </section>

      {/* Certifications */}
      <section className="card p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h3 className="text-base font-semibold text-slate-900 dark:text-white">Certifications</h3>
          <button
            type="button"
            onClick={() =>
              setDraft({
                ...draft,
                certifications: [
                  ...(draft.certifications || []),
                  { name: '', issuer: '', date: '', url: '' },
                ],
              })
            }
            className="btn-secondary px-3 py-1.5 text-xs"
          >
            <Plus className="h-3.5 w-3.5" /> Add Certification
          </button>
        </div>
        <div className="space-y-3">
          {(draft.certifications || []).map((cert, idx) => (
            <div key={idx} className="grid gap-2 sm:grid-cols-[1fr_1fr_120px_auto]">
              <input
                type="text"
                placeholder="Certification Name"
                value={cert.name}
                onChange={(e) => updateListItem('certifications', idx, { name: e.target.value })}
                className="input py-2"
              />
              <input
                type="text"
                placeholder="Issuer"
                value={cert.issuer}
                onChange={(e) => updateListItem('certifications', idx, { issuer: e.target.value })}
                className="input py-2"
              />
              <input
                type="text"
                placeholder="Year"
                value={cert.date}
                onChange={(e) => updateListItem('certifications', idx, { date: e.target.value })}
                className="input py-2"
              />
              <button
                type="button"
                onClick={() => removeListItem('certifications', idx)}
                className="btn-secondary px-2.5 py-2 text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/50"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      </section>

      <div className="flex justify-end gap-2 pb-4">
        <button
          type="button"
          onClick={() => {
            setDraft(cloneProfile(profile))
            setEditing(false)
          }}
          className="btn-secondary"
        >
          Cancel
        </button>
        <button type="submit" disabled={saving} className="btn-primary px-6">
          {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
          Save Profile
        </button>
      </div>
    </form>
  )
}
