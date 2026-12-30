import { X } from 'lucide-react'
import { Field } from './ui'
import SkillsInput from './SkillsInput'

function Bullets({ title, bullets = [], onChange }) {
  return (
    <fieldset>
      <legend className="mb-2 text-sm font-medium">{title}</legend>
      <div className="space-y-2">
        {bullets.map((bullet, idx) => (
          <div key={idx} className="flex items-start gap-1">
            <textarea
              rows={2}
              aria-label={`${title}, point ${idx + 1}`}
              value={bullet}
              onChange={(e) => onChange(bullets.map((b, i) => (i === idx ? e.target.value : b)))}
              className="input"
            />
            <button
              type="button"
              aria-label={`Remove point ${idx + 1}`}
              onClick={() => onChange(bullets.filter((_, i) => i !== idx))}
              className="p-2 text-muted hover:text-danger"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        ))}
      </div>
      <button type="button" onClick={() => onChange([...bullets, ''])} className="link mt-2 text-sm">
        Add point
      </button>
    </fieldset>
  )
}

export default function CvEditor({ cv, setCv }) {
  const set = (key, value) => setCv((prev) => ({ ...prev, [key]: value }))
  const setBullets = (key, idx) => (bullets) =>
    setCv((prev) => ({
      ...prev,
      [key]: prev[key].map((item, i) => (i === idx ? { ...item, bullets } : item)),
    }))

  return (
    <div className="space-y-6 bg-surface p-5 sm:p-7">
      <Field label="Headline">
        <input type="text" value={cv.title || ''} onChange={(e) => set('title', e.target.value)} className="input" />
      </Field>
      <Field label="Summary">
        <textarea rows={5} value={cv.summary || ''} onChange={(e) => set('summary', e.target.value)} className="input" />
      </Field>
      <div>
        <div className="mb-2 text-sm font-medium">Skills</div>
        <SkillsInput skills={cv.skills || []} onChange={(skills) => set('skills', skills)} />
      </div>
      {(cv.experience || []).map((exp, idx) => (
        <Bullets
          key={`exp-${idx}`}
          title={[exp.role, exp.company].filter(Boolean).join(', ')}
          bullets={exp.bullets}
          onChange={setBullets('experience', idx)}
        />
      ))}
      {(cv.projects || []).map((project, idx) => (
        <Bullets
          key={`project-${idx}`}
          title={project.name}
          bullets={project.bullets}
          onChange={setBullets('projects', idx)}
        />
      ))}
    </div>
  )
}
