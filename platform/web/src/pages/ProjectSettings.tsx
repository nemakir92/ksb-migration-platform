import { useEffect, useState } from 'react'
import { api } from '../api'
import { Page } from '../components/Shell'
import { ErrorNote, Icon } from '../components/ui'
import { useProject } from './useProject'

type Fw = { profiles: { id: string; kind: string; version: string; levels?: string[]; required?: boolean }[]; design_systems: { id: string }[] }

export default function ProjectSettings() {
  const { pid, project: p, reload } = useProject()
  const [fw, setFw] = useState<Fw | null>(null)
  const [tab, setTab] = useState('stack')
  const [msg, setMsg] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => { api.get<Fw>('/api/framework').then(setFw) }, [])
  if (!p || !fw) return <Page trail="Project settings"><span /></Page>
  const selected = new Set(p.security_profiles.split(',').filter(Boolean))
  const baseline = [...selected].find(s => s.startsWith('owasp-asvs')) ?? 'owasp-asvs-5.0-L2'
  const save = async (body: object) => {
    setErr(null)
    try { await api.put(`/api/projects/${pid}`, body); setMsg('Saved. Stages that use this setting pick it up on their next run.'); reload() }
    catch (e) { setErr((e as Error).message) }
  }
  const setProfiles = (next: Set<string>) => save({ security_profiles: [...next].join(',') })
  const overlays = fw.profiles.filter(x => x.kind === 'overlay')
  const asvs = fw.profiles.find(x => x.id.startsWith('owasp-asvs'))
  return <Page trail={<>{p.name} / <strong style={{ color: 'var(--text-body)' }}>Project settings</strong></>}>
    <div><h1>Project settings</h1><div className="muted">Settings for this project only.</div></div>
    <ErrorNote error={err} />
    {msg && <div className="alert ok"><Icon name="check_circle" color="var(--ok)" />{msg}</div>}
    <section className="card">
      <div className="tabs" role="tablist">{[['stack', 'Stack'], ['ds', 'Design system'], ['security', 'Security']].map(([k, l]) =>
        <button key={k} role="tab" aria-selected={tab === k} className={'tab' + (tab === k ? ' on' : '')} onClick={() => setTab(k)}>{l}</button>)}</div>
      <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        {tab === 'stack' && <>
          <h2>Target stack</h2><span className="muted">v0.1 supports one stack. Other options appear here when the platform supports them.</span>
          {[['Frontend', 'React + TypeScript'], ['Backend', 'Spring Boot · Java 21'], ['Database', 'PostgreSQL 16 · Flyway'], ['Sign-in', 'KSB SAML via ksb-login'], ['Runtime', 'Container image + Compose']].map(([k, v]) =>
            <div key={k} className="row"><span className="muted" style={{ width: 120 }}>{k}</span><span className="chip"><Icon name="radio_button_checked" size={16} color="var(--text-accent)" />{v}</span></div>)}
        </>}
        {tab === 'ds' && <>
          <h2>Design system</h2><span className="muted">The frontend agent builds screens from this system, using its widget map.</span>
          {fw.design_systems.map(d => <label key={d.id} className="row"><input type="radio" name="ds" checked={p.design_system === d.id} onChange={() => save({ design_system: d.id })} /> {d.id}</label>)}
        </>}
        {tab === 'security' && <>
          <h2>Security profiles</h2><span className="muted">One baseline plus overlays. Where they overlap, the stricter control applies.</span>
          {asvs && <fieldset style={{ border: '1px solid var(--divider)', borderRadius: 4, padding: 12 }}><legend className="caption muted">Baseline</legend>
            {(asvs.levels || ['L1', 'L2', 'L3']).map(l => { const id = `${asvs.id}-${l}`; return <label key={id} className="row" style={{ padding: 4 }}>
              <input type="radio" name="asvs" checked={baseline === id} onChange={() => { const n = new Set([...selected].filter(s => !s.startsWith('owasp-asvs'))); n.add(id); setProfiles(n) }} /> OWASP ASVS 5.0 · Level {l.slice(1)}</label> })}
          </fieldset>}
          <fieldset style={{ border: '1px solid var(--divider)', borderRadius: 4, padding: 12 }}><legend className="caption muted">Overlays</legend>
            {overlays.map(o => <label key={o.id} className="row" style={{ padding: 4 }}>
              <input type="checkbox" checked={selected.has(o.id) || !!o.required} disabled={!!o.required}
                onChange={e => { const n = new Set(selected); e.target.checked ? n.add(o.id) : n.delete(o.id); setProfiles(n) }} /> {o.id} v{o.version}{o.required ? ' (required)' : ''}</label>)}
          </fieldset>
        </>}
      </div>
    </section>
  </Page>
}
