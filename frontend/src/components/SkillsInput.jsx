import { useState } from 'react'
import { X } from 'lucide-react'

export default function SkillsInput({ skills = [], onChange }) {
  const [value, setValue] = useState('')

  const add = () => {
    const skill = value.trim()
    if (skill && !skills.includes(skill)) onChange([...skills, skill])
    setValue('')
  }

  return (
    <div>
      {skills.length > 0 && (
        <ul className="mb-3 flex flex-wrap gap-1.5">
          {skills.map((skill, idx) => (
            <li key={`${skill}-${idx}`} className="flex items-center rounded-sm bg-canvas text-sm">
              <span className="py-1 pl-2">{skill}</span>
              <button
                type="button"
                aria-label={`Remove ${skill}`}
                onClick={() => onChange(skills.filter((_, i) => i !== idx))}
                className="px-1.5 py-1.5 text-muted hover:text-danger"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="flex gap-2">
        <input
          type="text"
          aria-label="Add a skill"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              e.preventDefault()
              add()
            }
          }}
          placeholder="Add a skill"
          className="input"
        />
        <button type="button" onClick={add} className="btn shrink-0">
          Add
        </button>
      </div>
    </div>
  )
}
