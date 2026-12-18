import { useEffect, useState } from 'react'
import { api } from '../api'
import { Page } from '../components/Shell'
import { Icon } from '../components/ui'

type Agent = { id: string; kind: string; title: string; stage?: number; version: string; model?: string; skills?: string[]; _path: string; body: string; gate?: { approver_role?: string }; hooks?: { stage: string; skill: string; blocking: boolean }[] }
type Skill = { id: string; group: string; version: string; used_by?: string[]; deterministic_first?: string | null; _path: string; body: string; rules?: string | null }
type Profile = { id: string; kind: string; version: string; body: string; controls: string; owner?: string; required?: boolean }
type Fw = { agents: Agent[]; skills: Skill[]; profiles: Profile[] }

function useFw() {
  const [fw, setFw] = useState<Fw | null>(null)
  useEffect(() => { api.get<Fw>('/api/framework').then(setFw) }, [])
  return fw
}

export function Agents() {
  const fw = useFw()
  const [sel, setSel] = useState<string | null>(null)
  const [filter, setFilter] = useState('')
  if (!fw) return <Page trail="Agents & skills"><span /></Page>
  const groups: [string, Agent[]][] = [
    ['Stage agents', fw.agents.filter(a => a.kind === 'stage').sort((a, b) => (a.stage ?? 0) - (b.stage ?? 0))],
    ['Cross-cutting', fw.agents.filter(a => a.kind === 'cross-cutting')],
    ['Support agents', fw.agents.filter(a => a.kind === 'support')],
  ]
  const agent = fw.agents.find(a => a.id === sel)
  const skill = fw.skills.find(s => s.id === sel)
  const skillGroups = [...new Set(fw.skills.map(s => s.group))].sort()
  const match = (t: string) => t.toLowerCase().includes(filter.toLowerCase())
  return <Page trail={<>Platform / <strong style={{ color: 'var(--text-body)' }}>Agents & skills</strong></>}>
    <div className="page-head"><div className="grow"><h1>Agents & skills</h1>
      <div className="muted">{fw.agents.length} agents and {fw.skills.length} skills, loaded from the Markdown files in <span className="mono">framework/</span>. Edit the files and press Reload.</div></div>
      <button className="btn outlined" onClick={() => api.post('/api/framework/reload').then(() => location.reload())}><Icon name="refresh" />Reload</button></div>
    <div className="cols">
      <nav className="card" style={{ flex: '1 1 280px', minWidth: 0, maxHeight: '75vh', overflowY: 'auto' }} aria-label="Agents and skills">
        <div className="card-body"><input type="text" placeholder="Filter" value={filter} onChange={e => setFilter(e.target.value)} aria-label="Filter agents and skills" /></div>
        {groups.map(([g, list]) => <div key={g}><div className="caption muted" style={{ padding: '4px 16px', textTransform: 'uppercase' }}>{g}</div>
          {list.filter(a => match(a.title + a.id)).map(a => <button key={a.id} onClick={() => setSel(a.id)} className="list-row"
            style={{ width: '100%', border: 0, background: sel === a.id ? 'var(--surface-selected)' : 'transparent', color: 'inherit', cursor: 'pointer', textAlign: 'left', padding: '8px 16px' }}>
            <span className="caption muted" style={{ width: 20 }}>{a.stage ?? '—'}</span><span className="grow">{a.title}</span><span className="caption muted">v{a.version}</span></button>)}</div>)}
        {skillGroups.map(g => <div key={g}><div className="caption muted" style={{ padding: '4px 16px', textTransform: 'uppercase' }}>Skills · {g}</div>
          {fw.skills.filter(s => s.group === g && match(s.id)).map(s => <button key={s.id} onClick={() => setSel(s.id)} className="list-row mono"
            style={{ width: '100%', border: 0, background: sel === s.id ? 'var(--surface-selected)' : 'transparent', color: 'inherit', cursor: 'pointer', textAlign: 'left', padding: '6px 16px' }}>{s.id}</button>)}</div>)}
      </nav>
      <section className="card" style={{ flex: '999 1 520px', minWidth: 0 }}>
        {agent && <><div className="card-head"><span className="grow">{agent.title}</span><span className="mono">{agent._path}</span></div>
          <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div className="row">{agent.model && <span className="chip">model: {agent.model}</span>}{agent.gate?.approver_role && <span className="chip">approver: {agent.gate.approver_role}</span>}</div>
            {!!agent.skills?.length && <div className="row" style={{ gap: 6 }}>{agent.skills.map(s => <button key={s} className="chip" style={{ cursor: 'pointer' }} onClick={() => setSel(s)}>{s}</button>)}</div>}
            {!!agent.hooks?.length && <div className="caption muted">Hooks: {agent.hooks.map(h => `${h.stage}→${h.skill}${h.blocking ? ' (blocking)' : ''}`).join(' · ')}</div>}
            <pre className="log file">{agent.body}</pre></div></>}
        {skill && <><div className="card-head"><span className="grow">{skill.id}</span><span className="mono">{skill._path}</span></div>
          <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div className="caption muted">Used by: {(skill.used_by || []).join(', ')}{skill.deterministic_first ? ` · tool first: ${skill.deterministic_first}` : ''}</div>
            <pre className="log file">{skill.body}</pre>
            {skill.rules && <><h3>rules.yaml</h3><pre className="log">{skill.rules}</pre></>}</div></>}
        {!agent && !skill && <div className="empty">Choose an agent or skill to read its Markdown definition.</div>}
      </section>
    </div>
  </Page>
}

export function Profiles() {
  const fw = useFw()
  const [sel, setSel] = useState<string | null>(null)
  if (!fw) return <Page trail="Security profiles"><span /></Page>
  const p = fw.profiles.find(x => x.id === sel) ?? fw.profiles[0]
  return <Page trail={<>Platform / <strong style={{ color: 'var(--text-body)' }}>Security profiles</strong></>}>
    <div><h1>Security profiles</h1><div className="muted">From <span className="mono">framework/security-profiles/</span>: PROFILE.md and controls.yaml per profile.</div></div>
    <div className="cols">
      <nav className="card" style={{ flex: '1 1 240px' }} aria-label="Profiles">{fw.profiles.map(x =>
        <button key={x.id} onClick={() => setSel(x.id)} className="list-row" style={{ width: '100%', border: 0, background: p?.id === x.id ? 'var(--surface-selected)' : 'transparent', color: 'inherit', cursor: 'pointer', textAlign: 'left' }}>
          <span className="grow">{x.id}<div className="caption muted">{x.kind} · v{x.version}{x.required ? ' · required' : ''}</div></span></button>)}</nav>
      {p && <section className="card" style={{ flex: '999 1 520px', minWidth: 0 }}>
        <div className="card-head">{p.id}</div>
        <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <pre className="log">{p.body}</pre><h3>controls.yaml</h3><pre className="log file">{p.controls || '(empty)'}</pre></div></section>}
    </div>
  </Page>
}
