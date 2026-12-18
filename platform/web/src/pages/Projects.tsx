import { FormEvent, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ago, api, Project } from '../api'
import { Page, useApp } from '../components/Shell'
import { Empty, ErrorNote, Icon, Modal, Progress, StatusLabel } from '../components/ui'

export default function Projects() {
  const [list, setList] = useState<Project[] | null>(null)
  const [showNew, setShowNew] = useState(false)
  const { setOpenProjectId } = useApp()
  const load = () => api.get<Project[]>('/api/projects').then(setList).catch(() => setList([]))
  useEffect(() => { load(); const i = setInterval(load, 5000); return () => clearInterval(i) }, [])
  const waiting = list?.filter(p => p.current?.status === 'awaiting_approval').length ?? 0
  const running = list?.filter(p => p.current?.status === 'running').length ?? 0
  return <Page trail={<>Workspace / <strong style={{ color: 'var(--text-body)' }}>All projects</strong></>}>
    <div className="page-head">
      <div className="grow"><h1>All projects</h1><div className="muted">One project per Mendix app · React + Spring Boot + PostgreSQL</div></div>
      <button className="btn" onClick={() => setShowNew(true)}><Icon name="add" />New project</button>
    </div>
    <div className="kpis">
      <div className="card kpi"><b>{list?.length ?? '–'}</b>Projects</div>
      <div className="card kpi"><b style={{ color: 'var(--text-accent)' }}>{running}</b>Agent running</div>
      <div className="card kpi"><b style={{ color: 'var(--warn)' }}>{waiting}</b>Awaiting approval</div>
    </div>
    <section className="card">
      <div className="card-head"><span className="grow">Projects</span></div>
      {list && list.length === 0 && <Empty>No projects yet. Create one by uploading a Mendix <span className="mono">.mpk</span> export.</Empty>}
      {list && list.length > 0 && <div style={{ overflowX: 'auto' }}><table className="t" style={{ minWidth: 720 }}>
        <thead><tr><th style={{ width: '30%' }}>Project</th><th style={{ width: '30%' }}>Pipeline</th><th style={{ width: '22%' }}>Gate</th><th style={{ width: '18%' }}>Created</th></tr></thead>
        <tbody>{list.map(p => <tr key={p.id}>
          <td><Link to={`/p/${p.id}`} onClick={() => setOpenProjectId(p.id)} style={{ fontWeight: 500 }}>{p.name}</Link>
            <div className="caption muted">Mendix {p.mendix_version ?? '…'}</div></td>
          <td><div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            <span>{p.current ? `Stage ${p.current.stage} · ${p.current.title}` : 'Analysis complete · building slices'}</span>
            <Progress value={((p.approved_stages ?? 0) / 7) * 100} /></div></td>
          <td>{p.current ? <StatusLabel status={p.current.status} /> : <StatusLabel status="approved" />}</td>
          <td className="muted">{ago(p.created_at)}</td>
        </tr>)}</tbody></table></div>}
    </section>
    {showNew && <NewProject onClose={() => setShowNew(false)} onCreated={() => { setShowNew(false); load() }} />}
  </Page>
}

function NewProject({ onClose, onCreated }: { onClose: () => void; onCreated: () => void }) {
  const [name, setName] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const nav = useNavigate()
  const { setOpenProjectId } = useApp()
  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (!file) return setError('Choose a .mpk file')
    setBusy(true); setError(null)
    const fd = new FormData()
    fd.append('name', name || file.name.replace(/\.mpk$/i, '').replace(/_/g, ' '))
    fd.append('file', file)
    try {
      const r = await api.post<{ id: string }>('/api/projects', fd)
      onCreated(); setOpenProjectId(r.id); nav(`/p/${r.id}`)
    } catch (err) { setError(String((err as Error).message)) } finally { setBusy(false) }
  }
  return <Modal title="New project" onClose={onClose}>
    <form onSubmit={submit} style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <span className="muted">Upload the Mendix project export (<strong>File → Export project package</strong> in Studio Pro). Stage 0 extracts the model right away; no AI is used for that step and no data leaves your machine.</span>
      <label className="field">Project name<input type="text" value={name} onChange={e => setName(e.target.value)} placeholder="e.g. Energy Management" /></label>
      <label className="field">Mendix package (.mpk)<input type="file" accept=".mpk" onChange={e => setFile(e.target.files?.[0] ?? null)} /></label>
      <ErrorNote error={error} />
      <div className="row" style={{ justifyContent: 'flex-end' }}>
        <button type="button" className="btn outlined" onClick={onClose}>Cancel</button>
        <button className="btn" disabled={busy}>{busy ? 'Uploading…' : 'Create and extract'}</button>
      </div>
    </form>
  </Modal>
}
