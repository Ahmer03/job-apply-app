import { ExternalLink, Mail, MapPin, Phone } from 'lucide-react'

function getInitials(name) {
  if (!name) return '?'
  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() || '')
    .join('')
}

function normalizeUrl(url) {
  if (!url) return ''
  const trimmed = url.trim()
  if (trimmed.startsWith('http://') || trimmed.startsWith('https://')) return trimmed
  return `https://${trimmed}`
}

export default function ProfileHeader({ profile, actions }) {
  const initials = getInitials(profile?.name)

  return (
    <section className="card overflow-hidden">
      {/* Calm banner */}
      <div className="h-28 bg-gradient-to-r from-brand-700 via-brand-600 to-slate-600 sm:h-36 dark:from-brand-900 dark:via-slate-800 dark:to-slate-900" />

      <div className="px-5 pb-6 sm:px-8">
        <div className="-mt-12 flex flex-col gap-4 sm:-mt-14 sm:flex-row sm:items-end sm:justify-between">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-end">
            {/* Photo placeholder */}
            <div className="flex h-24 w-24 shrink-0 items-center justify-center overflow-hidden rounded-full border-4 border-white bg-gradient-to-br from-brand-100 to-slate-200 text-2xl font-semibold text-brand-700 shadow-sm sm:h-28 sm:w-28 sm:text-3xl dark:border-slate-900 dark:from-brand-900 dark:to-slate-800 dark:text-brand-200">
              {profile?.photo_url ? (
                <img
                  src={profile.photo_url}
                  alt={profile.name || 'Profile photo'}
                  className="h-full w-full object-cover"
                />
              ) : (
                initials
              )}
            </div>

            <div className="pb-1">
              <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl dark:text-white">
                {profile?.name || 'Your Name'}
              </h1>
              <p className="mt-0.5 text-sm font-medium text-slate-600 sm:text-base dark:text-slate-300">
                {profile?.title || 'Add your professional title in Profile'}
              </p>
            </div>
          </div>

          {actions && <div className="flex flex-wrap items-center gap-2 pb-1">{actions}</div>}
        </div>

        {/* Contact & link pills */}
        <div className="mt-5 flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-slate-600 sm:text-sm dark:text-slate-400">
          {profile?.location && (
            <span className="inline-flex items-center gap-1.5">
              <MapPin className="h-3.5 w-3.5 text-slate-400" />
              {profile.location}
            </span>
          )}
          {profile?.email && (
            <a
              href={`mailto:${profile.email}`}
              className="inline-flex items-center gap-1.5 transition hover:text-brand-600 dark:hover:text-brand-400"
            >
              <Mail className="h-3.5 w-3.5 text-slate-400" />
              {profile.email}
            </a>
          )}
          {profile?.phone && (
            <span className="inline-flex items-center gap-1.5">
              <Phone className="h-3.5 w-3.5 text-slate-400" />
              {profile.phone}
            </span>
          )}
        </div>

        {profile?.links?.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-2">
            {profile.links
              .filter((link) => link.url)
              .map((link, idx) => (
                <a
                  key={`${link.label}-${idx}`}
                  href={normalizeUrl(link.url)}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700 transition hover:border-brand-300 hover:bg-brand-50 hover:text-brand-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:border-brand-600 dark:hover:bg-brand-950/50 dark:hover:text-brand-300"
                >
                  {link.label || link.url}
                  <ExternalLink className="h-3 w-3" />
                </a>
              ))}
          </div>
        )}
      </div>
    </section>
  )
}
