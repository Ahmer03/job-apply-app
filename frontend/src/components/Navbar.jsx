import { Briefcase, FilePlus2, History, Moon, Sun, User } from 'lucide-react'

const NAV_ITEMS = [
  { id: 'profile', label: 'Profile', icon: User },
  { id: 'apply', label: 'New Application', icon: FilePlus2 },
  { id: 'history', label: 'History', icon: History },
]

export default function Navbar({ activeTab, onChangeTab, darkMode, onToggleDark, aiStatus, applicationCount }) {
  return (
    <header className="sticky top-0 z-30 border-b border-slate-200/80 bg-white/85 backdrop-blur-md dark:border-slate-800 dark:bg-slate-900/85">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6">
        <button
          type="button"
          onClick={() => onChangeTab('profile')}
          className="flex items-center gap-2.5 text-left focus:outline-none"
        >
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-600 text-white shadow-sm dark:bg-brand-500">
            <Briefcase className="h-4 w-4" strokeWidth={2.2} />
          </div>
          <div className="hidden sm:block">
            <div className="text-sm font-semibold tracking-tight text-slate-900 dark:text-white">
              ApplyCraft
            </div>
            <div className="text-[11px] text-slate-500 dark:text-slate-400">
              Personal Job Assistant
            </div>
          </div>
        </button>

        <nav className="flex items-center gap-1 rounded-xl bg-slate-100/90 p-1 dark:bg-slate-800/80">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon
            const active = activeTab === item.id
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onChangeTab(item.id)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition sm:text-sm ${
                  active
                    ? 'bg-white text-brand-700 shadow-sm dark:bg-slate-700 dark:text-white'
                    : 'text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-100'
                }`}
              >
                <Icon className="h-4 w-4" />
                <span className="hidden xs:inline sm:inline">{item.label}</span>
                {item.id === 'history' && applicationCount > 0 && (
                  <span className="ml-0.5 rounded-full bg-brand-100 px-1.5 py-0.5 text-[10px] font-semibold text-brand-700 dark:bg-brand-900/60 dark:text-brand-200">
                    {applicationCount}
                  </span>
                )}
              </button>
            )
          })}
        </nav>

        <div className="flex items-center gap-2">
          {aiStatus && (
            <span
              title={
                aiStatus.configured
                  ? `Connected to ${aiStatus.provider} (${aiStatus.model})`
                  : 'Running in local keyword-tailoring mode. Add an API key to backend/.env to enable AI rewording.'
              }
              className={`hidden items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium md:inline-flex ${
                aiStatus.configured
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-800/60 dark:bg-emerald-950/50 dark:text-emerald-300'
                  : 'border-slate-200 bg-slate-100 text-slate-600 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300'
              }`}
            >
              <span
                className={`h-1.5 w-1.5 rounded-full ${
                  aiStatus.configured ? 'bg-emerald-500' : 'bg-slate-400'
                }`}
              />
              {aiStatus.configured ? `${aiStatus.provider} ready` : 'Local mode'}
            </span>
          )}
          <button
            type="button"
            onClick={onToggleDark}
            aria-label={darkMode ? 'Switch to light mode' : 'Switch to dark mode'}
            className="flex h-9 w-9 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-600 transition hover:bg-slate-50 hover:text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700 dark:hover:text-white"
          >
            {darkMode ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
        </div>
      </div>
    </header>
  )
}
