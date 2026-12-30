/** On-screen version of the generated PDF. Always black on white, like the real page. */
function Section({ title, children }) {
  return (
    <section className="mt-4">
      <h3 className="border-b border-slate-300 pb-0.5 text-[11px] font-bold uppercase tracking-normal text-slate-700">
        {title}
      </h3>
      <div className="mt-1.5 space-y-2.5">{children}</div>
    </section>
  )
}

function Item({ title, dates, sub, bullets }) {
  return (
    <div>
      <div className="flex items-baseline justify-between gap-3">
        <span className="font-bold text-slate-900">{title}</span>
        <span className="shrink-0 text-[11px] text-slate-600">{dates}</span>
      </div>
      {sub && <p className="text-[11px] italic text-slate-600">{sub}</p>}
      <ul className="list-disc pl-4">
        {(bullets || []).filter((b) => b.trim()).map((b, idx) => <li key={idx}>{b}</li>)}
      </ul>
    </div>
  )
}

const dash = (...parts) => parts.filter(Boolean).join(' — ')

export default function CvPreview({ cv }) {
  const contact = [cv.location, cv.email, cv.phone, ...(cv.links || []).map((l) => l.label || l.url)]
  return (
    <article className="mx-auto max-w-[46rem] bg-white p-6 font-paper text-xs leading-[1.45] text-slate-800 shadow-[0_1px_3px_rgb(0_0_0/0.18)] sm:p-9">
      <header className="border-b border-slate-800 pb-2">
        <h2 className="text-xl font-bold leading-tight text-slate-900">{cv.name || 'Your name'}</h2>
        {cv.title && <p className="text-slate-600">{cv.title}</p>}
        <p className="mt-1 text-[11px] text-slate-600">{contact.filter(Boolean).join('  |  ')}</p>
      </header>
      {cv.summary && <Section title="Summary"><p>{cv.summary}</p></Section>}
      {cv.skills?.length > 0 && <Section title="Skills"><p>{cv.skills.join('  •  ')}</p></Section>}
      {cv.experience?.length > 0 && (
        <Section title="Experience">
          {cv.experience.map((exp, idx) => (
            <Item key={idx} title={dash(exp.role, exp.company)} dates={exp.dates} sub={exp.location} bullets={exp.bullets} />
          ))}
        </Section>
      )}
      {cv.projects?.length > 0 && (
        <Section title="Projects">
          {cv.projects.map((p, idx) => (
            <Item key={idx} title={p.name} dates={p.dates} sub={p.tech} bullets={p.bullets} />
          ))}
        </Section>
      )}
      {cv.education?.length > 0 && (
        <Section title="Education">
          {cv.education.map((edu, idx) => (
            <Item
              key={idx}
              title={dash(edu.degree, edu.school)}
              dates={edu.dates}
              sub={[edu.location, edu.details].filter(Boolean).join(' | ')}
            />
          ))}
        </Section>
      )}
      {cv.certifications?.length > 0 && (
        <Section title="Certifications">
          <ul className="list-disc pl-4">
            {cv.certifications.map((cert, idx) => (
              <li key={idx}>
                {dash(cert.name, cert.issuer)}
                {cert.date ? ` (${cert.date})` : ''}
              </li>
            ))}
          </ul>
        </Section>
      )}
    </article>
  )
}
