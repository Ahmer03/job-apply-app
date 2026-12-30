import { useEffect, useState } from 'react'
import { saveProfile, uploadAndParseCv } from '../api'
import ProfileEditor from '../components/ProfileEditor'
import ProfileView from '../components/ProfileView'
import { FileButton, Notice } from '../components/ui'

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

export default function ProfilePage({ profile, onProfileSaved }) {
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(() => cloneProfile(profile))
  const [saving, setSaving] = useState(false)
  const [parsingCv, setParsingCv] = useState(false)
  const [cvNotice, setCvNotice] = useState('')
  const [savedNotice, setSavedNotice] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    // Do not discard edits in progress when the profile is saved from another tab
    if (!editing) setDraft(cloneProfile(profile))
  }, [profile])

  const handleCvUpload = async (file) => {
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
        parsed.notice || `Extracted details from "${file.name}". Check it below.`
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

  const startEditing = () => {
    setDraft(cloneProfile(profile))
    setCvNotice('')
    setError('')
    setEditing(true)
  }

  if (editing) {
    return (
      <ProfileEditor
        draft={draft}
        setDraft={setDraft}
        onSubmit={handleSave}
        onCancel={() => {
          setDraft(cloneProfile(profile))
          setCvNotice('')
          setError('')
          setEditing(false)
        }}
        onImport={handleCvUpload}
        importing={parsingCv}
        saving={saving}
        importNotice={cvNotice}
        error={error}
      />
    )
  }

  return (
    <>
      {error && (
        <Notice tone="error" className="mb-6 max-w-4xl">
          {error}
        </Notice>
      )}
      {savedNotice && (
        <Notice tone="success" className="mb-6 max-w-4xl">
          Profile saved.
        </Notice>
      )}
      <ProfileView
        profile={profile}
        actions={
          <>
            <FileButton onFile={handleCvUpload} disabled={parsingCv}>
              {parsingCv ? 'Reading CV…' : 'Import from CV'}
            </FileButton>
            <button type="button" onClick={startEditing} className="btn">
              Edit profile
            </button>
          </>
        }
      />
    </>
  )
}
