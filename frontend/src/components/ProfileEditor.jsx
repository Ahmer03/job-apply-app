import { Field, FileButton, Notice, PageHeader, Row } from './ui'
import SkillsInput from './SkillsInput'

const LISTS = [
  {
    key: 'experience', title: 'Experience', add: 'Add job', bullets: true,
    fields: { role: 'Job title', company: 'Company', location: 'Location', dates: 'Dates' },
  },
  {
    key: 'projects', title: 'Projects', add: 'Add project', bullets: true,
    fields: { name: 'Name', tech: 'Technologies', dates: 'Dates', link: 'Link' },
  },
  {
    key: 'education', title: 'Education', add: 'Add education',
    fields: { degree: 'Degree', school: 'School', dates: 'Dates', location: 'Location', details: 'Details, such as GPA' },
  },
  {
    key: 'certifications', title: 'Certifications', add: 'Add certification',
    fields: { name: 'Name', issuer: 'Issuer', date: 'Date', url: 'Link' },
  },
]
const LINKS = { key: 'links', title: 'Links', add: 'Add link', fields: { label: 'Label, such as GitHub', url: 'Address' } }

const BASICS = [
  ['name', 'Full name', 'text'],
  ['title', 'Headline', 'text'],
  ['email', 'Email', 'email'],
  ['phone', 'Phone', 'tel'],
  ['location', 'Location', 'text'],
  ['photo_url', 'Photo link (optional)', 'url'],
]

function ListRow({ config, items, onChange }) {
  const { title, add, fields, bullets } = config
  const update = (idx, patch) => onChange(items.map((item, i) => (i === idx ? { ...item, ...patch } : item)))
  const blank = {
    ...Object.fromEntries(Object.keys(fields).map((name) => [name, ''])),
    ...(bullets ? { bullets: [] } : {}),
  }
  return (
    <Row
      title={title}
      action={
        <button type="button" onClick={() => onChange([...items, blank])} className="link text-sm">
          {add}
        </button>
      }
    >
      {items.length === 0 && <p className="text-muted">Nothing here yet.</p>}
      {items.map((item, idx) => (
        <div key={idx} className="[&+&]:mt-8 [&+&]:border-t [&+&]:border-dashed [&+&]:border-line [&+&]:pt-8">
          <div className="grid gap-4 sm:grid-cols-2">
            {Object.entries(fields).map(([name, label]) => (
              <Field key={name} label={label}>
                <input
                  type="text"
                  value={item[name] || ''}
                  onChange={(e) => update(idx, { [name]: e.target.value })}
                  className="input"
                />
              </Field>
            ))}
          </div>
          {bullets && (
            <Field label="What you did, one point per line" className="mt-4">
              <textarea
                rows={5}
                value={(item.bullets || []).join('\n')}
                onChange={(e) => update(idx, { bullets: e.target.value.split('\n') })}
                className="input"
              />
            </Field>
          )}
          <button
            type="button"
            onClick={() => onChange(items.filter((_, i) => i !== idx))}
            className="mt-3 text-sm text-danger underline-offset-[3px] hover:underline"
          >
            Remove
          </button>
        </div>
      ))}
    </Row>
  )
}

export default function ProfileEditor({
  draft, setDraft, onSubmit, onCancel, onImport, importing, saving, importNotice, error,
}) {
  const set = (key) => (value) => setDraft((prev) => ({ ...prev, [key]: value }))

  return (
    <form onSubmit={onSubmit} className="max-w-4xl">
      <PageHeader
        title="Edit profile"
        actions={
          <FileButton onFile={onImport} disabled={importing}>
            {importing ? 'Reading CV…' : 'Import from CV'}
          </FileButton>
        }
      >
        Every CV is built from what you write here.
      </PageHeader>

      {importNotice && (
        <Notice tone="warn" className="mb-6">
          {importNotice} Nothing is saved until you choose Save profile.
        </Notice>
      )}

      <Row title="Basics">
        <div className="grid gap-4 sm:grid-cols-2">
          {BASICS.map(([name, label, type]) => (
            <Field key={name} label={label}>
              <input
                type={type}
                required={name === 'name'}
                value={draft[name] || ''}
                onChange={(e) => set(name)(e.target.value)}
                className="input"
              />
            </Field>
          ))}
        </div>
      </Row>
      <Row title="Summary">
        <textarea
          aria-label="Summary"
          rows={5}
          value={draft.summary || ''}
          onChange={(e) => set('summary')(e.target.value)}
          className="input"
        />
      </Row>
      <ListRow config={LINKS} items={draft.links || []} onChange={set('links')} />
      <Row title="Skills">
        <SkillsInput skills={draft.skills || []} onChange={set('skills')} />
      </Row>
      {LISTS.map((config) => (
        <ListRow key={config.key} config={config} items={draft[config.key] || []} onChange={set(config.key)} />
      ))}

      <div className="sticky bottom-0 -mx-1 border-t border-line bg-surface px-1 py-4">
        {error && (
          <Notice tone="error" className="mb-3">
            {error}
          </Notice>
        )}
        <div className="flex justify-end gap-2">
          <button type="button" onClick={onCancel} className="btn">
            Cancel
          </button>
          <button type="submit" disabled={saving} className="btn btn-primary">
            {saving ? 'Saving…' : 'Save profile'}
          </button>
        </div>
      </div>
    </form>
  )
}
