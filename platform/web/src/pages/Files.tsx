import { useEffect, useState } from 'react'
import { api } from '../api'
import { Page } from '../components/Shell'
import { Empty, Icon } from '../components/ui'
import { useProject } from './useProject'

export default function Files() {
  const { pid, project: p } = useProject()
  const [sub, setSub] = useState<'migration' | 'app'>('migration')
  const [files, setFiles] = useState<string[]>([])
  const [filter, setFilter] = useState('')
  const [open, setOpen] = useState<{ path: string; content: string } | null>(null)
  useEffect(() => { api.get<string[]>(`/api/projects/${pid}/files?sub=${sub}`).then(setFiles).catch(() => setFiles([])) }, [pid, sub])
  const shown = files.filter(f => f.toLowerCase().includes(filter.toLowerCase())).slice(0, 800)
  return <Page trail={<>{p?.name ?? 'Project'} / <strong style={{ color: 'var(--text-body)' }}>Files</strong></>}>
    <div className="page-head"><div className="grow"><h1>Files</h1>
      <div className="muted">Everything the agents wrote. <span className="mono">migration/</span> holds the model, documents and stories; <span className="mono">app/</span> holds the generated application.
        {p?.workspace && <> On disk: <span className="mono">{p.workspace}</span></>}</div></div></div>
    <div className="cols">
      <section className="card" style={{ flex: '1 1 340px', minWidth: 0 }}>
        <div className="tabs">{(['migration', 'app'] as const).map(k =>
          <button key={k} className={'tab' + (sub === k ? ' on' : '')} onClick={() => setSub(k)}>{k}/</button>)}</div>
        <div className="card-body"><input type="text" placeholder="Filter files" value={filter} onChange={e => setFilter(e.target.value)} aria-label="Filter files" /></div>
        <div style={{ maxHeight: '65vh', overflowY: 'auto' }}>
          {shown.length === 0 && <Empty>No files yet.</Empty>}
          {shown.map(f => <button key={f} onClick={() => api.get<{ path: string; content: string }>(`/api/projects/${pid}/file?path=${encodeURIComponent(f)}`).then(setOpen)}
            className="list-row mono" style={{ width: '100%', border: 0, borderBottom: '1px solid var(--divider)', background: open?.path === f ? 'var(--surface-selected)' : 'transparent', color: 'var(--text-body)', cursor: 'pointer', textAlign: 'left' }}>
            <Icon name="description" size={16} color="var(--text-accent)" />{f.replace(/^(migration|app)\//, '')}</button>)}
        </div>
      </section>
      <section className="card" style={{ flex: '999 1 520px', minWidth: 0 }}>
        <div className="card-head mono">{open?.path ?? 'Select a file'}</div>
        {open ? <pre className="log file" style={{ border: 0 }}>{open.content}</pre> : <Empty>Choose a file on the left to read it.</Empty>}
      </section>
    </div>
  </Page>
}
