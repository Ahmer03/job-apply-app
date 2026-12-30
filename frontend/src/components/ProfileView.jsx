import { Row } from './ui'

const withProtocol = (url) => (/^https?:\/\//i.test(url.trim()) ? url.trim() : `https://${url.trim()}`)

function Entry({ title, subtitle, dates, bullets, children }) {
  return (
    <article className="[&+&]:mt-6">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4">
        <h3 className="text-[15px]">{title}</h3>
        {dates && <span className="text-sm tabular-nums text-muted">{dates}</span>}
      </div>
      {subtitle && <p className="text-sm text-muted">{subtitle}</p>}
      {children}
      {bullets?.length > 0 && (
        <ul className="mt-2 max-w-[70ch] list-disc space-y-1 pl-4 marker:text-muted">
          {bullets.map((bullet, idx) => (
            <li key={idx}>{bullet}</li>
          ))}
        </ul>
      )}
    </article>
  )
}

const join = (...parts) => parts.filter(Boolean).join(', ')
const Empty = ({ children }) => <p className="text-muted">{children}</p>

export default function ProfileView({ profile, actions }) {
  const links = (profile?.links || []).filter((link) => link.url)

  return (
    <div className="max-w-4xl">
      <header className="flex flex-wrap items-start justify-between gap-6 pb-8">
        <div className="flex min-w-0 items-start gap-5">
          {profile?.photo_url && (
            <img src={profile.photo_url} alt="" className="h-20 w-20 shrink-0 rounded object-cover" />
          )}
          <div className="min-w-0">
            <h1 className="text-[2rem] leading-tight">{profile?.name || 'Your profile'}</h1>
            <p className="mt-1 text-lg text-muted">
              {profile?.title || 'Import a CV or fill in your details to get started.'}
            </p>
            <p className="mt-4 flex flex-wrap gap-x-5 gap-y-1 text-sm">
              {[profile?.location, profile?.phone, profile?.email].filter(Boolean).map((item) => (
                <span key={item}>{item}</span>
              ))}
              {links.map((link, idx) => (
                <a key={idx} href={withProtocol(link.url)} target="_blank" rel="noreferrer" className="link">
                  {link.label || link.url}
                </a>
              ))}
            </p>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">{actions}</div>
      </header>

      <Row title="Summary">
        {profile?.summary ? <p className="max-w-[70ch]">{profile.summary}</p> : <Empty>No summary yet.</Empty>}
      </Row>
      <Row title="Experience">
        {profile?.experience?.length ? (
          profile.experience.map((exp, idx) => (
            <Entry
              key={idx}
              title={exp.role || exp.company}
              subtitle={exp.role ? join(exp.company, exp.location) : exp.location}
              dates={exp.dates}
              bullets={exp.bullets}
            />
          ))
        ) : (
          <Empty>No jobs added yet.</Empty>
        )}
      </Row>
      <Row title="Projects">
        {profile?.projects?.length ? (
          profile.projects.map((project, idx) => (
            <Entry key={idx} title={project.name} subtitle={project.tech} dates={project.dates} bullets={project.bullets}>
              {project.link && (
                <a href={withProtocol(project.link)} target="_blank" rel="noreferrer" className="link break-all text-sm">
                  {project.link.replace(/^https?:\/\//, '')}
                </a>
              )}
            </Entry>
          ))
        ) : (
          <Empty>No projects added yet.</Empty>
        )}
      </Row>
      <Row title="Skills">
        {profile?.skills?.length ? (
          <ul className="gap-x-8 sm:columns-2 lg:columns-3">
            {profile.skills.map((skill, idx) => (
              <li key={idx} className="break-inside-avoid py-0.5">
                {skill}
              </li>
            ))}
          </ul>
        ) : (
          <Empty>No skills added yet.</Empty>
        )}
      </Row>
      <Row title="Education">
        {profile?.education?.length ? (
          profile.education.map((edu, idx) => (
            <Entry
              key={idx}
              title={edu.degree || edu.school}
              subtitle={edu.degree ? join(edu.school, edu.location) : edu.location}
              dates={edu.dates}
            >
              {edu.details && <p className="mt-1 text-sm">{edu.details}</p>}
            </Entry>
          ))
        ) : (
          <Empty>No education added yet.</Empty>
        )}
      </Row>
      {profile?.certifications?.length > 0 && (
        <Row title="Certifications">
          {profile.certifications.map((cert, idx) => (
            <Entry key={idx} title={cert.name} subtitle={cert.issuer} dates={cert.date} />
          ))}
        </Row>
      )}
    </div>
  )
}
