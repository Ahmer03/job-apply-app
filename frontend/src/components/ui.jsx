import { cloneElement, useEffect, useId, useRef } from 'react'
import { X } from 'lucide-react'

export function PageHeader({ title, children, actions }) {
  return (
    <header className="mb-8 flex flex-wrap items-end justify-between gap-x-6 gap-y-4">
      <div className="min-w-0">
        <h1 className="text-[1.75rem] leading-tight">{title}</h1>
        {children && <div className="mt-1.5 max-w-[60ch] text-muted">{children}</div>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  )
}

/** Label, control and hint, wired together for screen readers. */
export function Field({ label, hint, className = '', children }) {
  const id = useId()
  return (
    <div className={className}>
      <label htmlFor={id} className="mb-1.5 block text-sm font-medium">
        {label}
      </label>
      {cloneElement(children, { id, 'aria-describedby': hint ? `${id}-hint` : undefined })}
      {hint && (
        <p id={`${id}-hint`} className="mt-1.5 text-sm text-muted">
          {hint}
        </p>
      )}
    </div>
  )
}

const TONES = { info: 'bg-canvas', success: 'bg-accent/10', warn: 'bg-warn/10', error: 'bg-danger/10' }

export function Notice({ tone = 'info', onDismiss, className = '', children }) {
  return (
    <div
      role={tone === 'error' ? 'alert' : 'status'}
      className={`flex items-start justify-between gap-4 rounded px-4 py-3 text-sm ${TONES[tone]} ${className}`}
    >
      <div className="min-w-0">{children}</div>
      {onDismiss && (
        <button type="button" onClick={onDismiss} aria-label="Dismiss" className="text-muted hover:text-ink">
          <X className="h-4 w-4" />
        </button>
      )}
    </div>
  )
}

/** Native modal dialog: handles focus, Escape and the backdrop. */
export function Dialog({ title, onClose, children, footer }) {
  const ref = useRef(null)
  const titleId = useId()
  useEffect(() => {
    const dialog = ref.current
    dialog.showModal()
    return () => dialog.close()
  }, [])
  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onCancel={(e) => {
        e.preventDefault()
        onClose()
      }}
      onClick={(e) => e.target === ref.current && onClose()}
      className="w-[calc(100%-2rem)] max-w-lg rounded-md border border-line bg-surface p-0 text-ink backdrop:bg-black/50"
    >
      <div className="p-6">
        <h2 id={titleId} className="text-xl">
          {title}
        </h2>
        <div className="mt-4">{children}</div>
        <div className="mt-6 flex flex-wrap justify-end gap-2">{footer}</div>
      </div>
    </dialog>
  )
}

export function FileButton({ onFile, disabled, className = 'btn', children }) {
  const inputRef = useRef(null)
  return (
    <>
      <input
        ref={inputRef}
        type="file"
        accept=".pdf,.docx,.txt,.md"
        className="hidden"
        onChange={(e) => {
          const file = e.target.files?.[0]
          e.target.value = ''
          if (file) onFile(file)
        }}
      />
      <button type="button" disabled={disabled} onClick={() => inputRef.current?.click()} className={className}>
        {children}
      </button>
    </>
  )
}

/** Section name on the left, content on the right: the layout of a printed CV. */
export function Row({ title, action, children }) {
  return (
    <section className="grid gap-x-10 gap-y-4 border-t border-line py-7 md:grid-cols-[9rem_minmax(0,1fr)]">
      <div className="flex items-baseline justify-between gap-3 md:flex-col md:justify-start">
        <h2 className="text-[15px]">{title}</h2>
        {action}
      </div>
      <div className="min-w-0">{children}</div>
    </section>
  )
}
