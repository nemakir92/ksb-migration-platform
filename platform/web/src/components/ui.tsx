import { ReactNode, useEffect, useRef } from 'react'

export const Icon = ({ name, filled, size, color, title }: { name: string; filled?: boolean; size?: number; color?: string; title?: string }) => (
  <span className={'icon' + (filled ? ' filled' : '')} aria-hidden={title ? undefined : true} title={title}
    style={{ fontSize: size, color }}>{name}</span>
)

export const STATUS: Record<string, { label: string; color: string; icon: string }> = {
  not_started: { label: 'Not started', color: 'var(--inactive)', icon: 'radio_button_unchecked' },
  running: { label: 'Agent running', color: 'var(--ksb-blue)', icon: 'autorenew' },
  awaiting_approval: { label: 'Awaiting approval', color: 'var(--warn)', icon: 'pending' },
  approved: { label: 'Approved', color: 'var(--ok)', icon: 'check_circle' },
  changes_requested: { label: 'Changes requested', color: 'var(--warn)', icon: 'edit_note' },
  failed: { label: 'Failed', color: 'var(--alarm)', icon: 'error' },
  escalated: { label: 'Escalated (3 rounds)', color: 'var(--alarm)', icon: 'report' },
}

export const StatusLabel = ({ status }: { status: string }) => {
  const s = STATUS[status] || STATUS.not_started
  return <span className="status"><span className="dot" style={{ background: s.color }} />{s.label}</span>
}

export const Progress = ({ value, color }: { value: number; color?: string }) => (
  <div className="progress" role="progressbar" aria-valuenow={Math.round(value)} aria-valuemin={0} aria-valuemax={100}>
    <span style={{ width: `${Math.max(0, Math.min(100, value))}%`, background: color }} />
  </div>
)

export function Modal({ title, onClose, children, wide, footer }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean; footer?: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const h = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', h)
    ref.current?.focus()
    return () => window.removeEventListener('keydown', h)
  }, [onClose])
  return <>
    <div className="scrim" onClick={onClose} />
    <div className={'modal' + (wide ? ' wide' : '')} role="dialog" aria-modal="true" aria-label={title} tabIndex={-1} ref={ref}>
      <div className="panel-head"><h2 className="grow">{title}</h2>
        <button className="iconbtn" aria-label="Close" onClick={onClose}><Icon name="close" /></button></div>
      <div className="panel-body">{children}</div>
      {footer && <div className="panel-head" style={{ borderTop: '1px solid var(--divider)', borderBottom: 0, justifyContent: 'flex-end' }}>{footer}</div>}
    </div>
  </>
}

export const Empty = ({ children }: { children: ReactNode }) => <div className="empty">{children}</div>

export function ErrorNote({ error }: { error: string | null }) {
  if (!error) return null
  return <div className="alert error" role="alert"><Icon name="error" />{error}</div>
}
