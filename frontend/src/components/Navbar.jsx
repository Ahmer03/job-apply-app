const NAV_ITEMS = [
  { id: 'apply', label: 'New application' },
  { id: 'history', label: 'History' },
  { id: 'profile', label: 'Profile' },
]

export default function Navbar({
  activeTab,
  onChangeTab,
  darkMode,
  onToggleDark,
  aiStatus,
  emailStatus,
  applicationCount,
}) {
  return (
    <aside className="border-b border-line bg-canvas lg:sticky lg:top-0 lg:flex lg:h-screen lg:flex-col lg:border-b-0 lg:border-r">
      <div className="flex items-center justify-between px-5 pt-4 lg:px-6 lg:pt-8">
        <span className="text-lg font-bold tracking-tight">ApplyCraft</span>
        <button type="button" onClick={onToggleDark} className="quiet lg:hidden">
          {darkMode ? 'Light' : 'Dark'}
        </button>
      </div>

      <nav aria-label="Main" className="flex gap-5 overflow-x-auto px-5 lg:mt-8 lg:flex-col lg:gap-0.5 lg:px-3">
        {NAV_ITEMS.map(({ id, label }) => {
          const active = activeTab === id
          return (
            <button
              key={id}
              type="button"
              aria-current={active ? 'page' : undefined}
              onClick={() => onChangeTab(id)}
              className={`flex shrink-0 items-baseline justify-between gap-2 border-b-2 py-3 text-[15px] lg:rounded lg:border-b-0 lg:px-3 lg:py-2 ${
                active
                  ? 'border-accent font-semibold text-ink lg:bg-surface'
                  : 'border-transparent text-muted hover:text-ink'
              }`}
            >
              <span>{label}</span>
              {id === 'history' && applicationCount > 0 && (
                <span className="text-sm font-normal tabular-nums text-muted">{applicationCount}</span>
              )}
            </button>
          )
        })}
      </nav>

      <div className="mt-auto hidden space-y-4 px-6 pb-6 text-sm lg:block">
        <dl className="space-y-3">
          <div>
            <dt className="text-muted">Writing</dt>
            <dd className="break-words">{aiStatus?.configured ? aiStatus.model : 'Local mode, no AI'}</dd>
          </div>
          <div>
            <dt className="text-muted">Sending from</dt>
            <dd className="break-words">{emailStatus?.configured ? emailStatus.user : 'Not set up'}</dd>
          </div>
        </dl>
        <button type="button" onClick={onToggleDark} className="quiet">
          {darkMode ? 'Use light theme' : 'Use dark theme'}
        </button>
      </div>
    </aside>
  )
}
