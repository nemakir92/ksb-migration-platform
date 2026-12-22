import { useEffect, useState } from 'react'
import { api, Slice, Stage, Story } from '../api'
import { Page } from '../components/Shell'
import { Empty, ErrorNote, Icon, Progress } from '../components/ui'
import StagePanel from './StagePanel'
import { useProject } from './useProject'

const short = (t?: string | null) => { if (!t) return ''; const l = t.split('\n')[0].replace(/\s*Full output:.*$/, ''); return l.length > 160 ? l.slice(0, 157) + '…' : l }
const since = (iso?: string) => { if (!iso) return ''; const m = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000)); return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h ${m % 60} min` }
const WHAT: Record<number, string> = { 7: 'developing (database, backend, frontend, tests)', 8: 'verifying: build, tests, story coverage', 9: 'reviewing' }

export default function Development() {
  const { pid, project: p, error } = useProject()
  const [err, setErr] = useState<string | null>(null)
  const [open, setOpen] = useState<{ slice: Slice; stage: number } | null>(null)
  const [runMsg, setRunMsg] = useState<string | null>(null)
  const [stories, setStories] = useState<Story[]>([])
  const [backlog, setBacklog] = useState<{ title: string; severity?: string; fix?: string; from?: string }[]>([])
  const [expanded, setExpanded] = useState<Record<string, boolean>>({})
  const planned0 = p?.stages?.find(s => s.stage === 4)?.status
  useEffect(() => { if (pid) api.get<Story[]>(`/api/projects/${pid}/stories`).then(setStories).catch(() => setStories([])) }, [pid, planned0])
  const doneCount = p?.slices?.filter(s => s.done).length ?? 0
  useEffect(() => { if (pid) api.get<typeof backlog>(`/api/projects/${pid}/backlog`).then(setBacklog).catch(() => setBacklog([])) }, [pid, doneCount])
  if (!p) return <Page trail="Development"><ErrorNote error={error} /></Page>
  const slices = p.slices || []
  const planned = p.stages?.find(s => s.stage === 6)?.status === 'approved'
  const done = slices.filter(s => s.done).length
  const develop = async (s: Slice) => {
    setErr(null)
    try { await api.post(`/api/projects/${pid}/slices/${encodeURIComponent(s.id)}/develop`) } catch (e) { setErr((e as Error).message) }
  }
  const [appUrl, setAppUrl] = useState<string | null>(null)
  const runApp = async () => {
    // open the tab now (inside the click), so the browser doesn't block it as a pop-up; point it at the app later
    const tab = window.open('', '_blank')
    if (tab) tab.document.write('<p style="font-family:sans-serif">Starting the app with docker compose… the first build takes a few minutes.</p>')
    setErr(null); setAppUrl(null); setRunMsg('Starting the app with docker compose… the first build takes a few minutes.')
    try {
      const r = await api.post<{ url: string }>(`/api/projects/${pid}/run-app`)
      setRunMsg('Running.'); setAppUrl(r.url)
      if (tab && !tab.closed) tab.location.href = r.url
    } catch (e) { setRunMsg(null); setErr((e as Error).message); if (tab && !tab.closed) tab.close() }
  }
  const stageInfo = (n: number): Stage => p.stages!.find(s => s.stage === n)!
  const byId = Object.fromEntries(stories.map(st => [st.id, st]))
  const assigned = new Set(slices.flatMap(s => s.stories))
  const unassigned = stories.filter(st => !assigned.has(st.id))
  const cont = async (s: Slice) => {
    setErr(null)
    try { await api.post(`/api/projects/${pid}/slices/${encodeURIComponent(s.id)}/continue`) } catch (e) { setErr((e as Error).message) }
  }
  const restart = async () => {
    if (!window.confirm('Restart the build phase? The approved stories and plan stay. The current app/ folder is archived (app-archive-<date>), all slice results are cleared, and the next slice starts from the platform skeleton.')) return
    setErr(null)
    try { await api.post(`/api/projects/${pid}/restart-build`) } catch (e) { setErr((e as Error).message) }
  }
  const toggleAll = async () => {
    setErr(null)
    try { await api.post(`/api/projects/${pid}/autopilot`, { on: !p.autopilot }) } catch (e) { setErr((e as Error).message) }
  }
  return <Page trail={<>{p.name} / <strong style={{ color: 'var(--text-body)' }}>Development</strong></>}>
    <div className="page-head">
      <div className="grow"><h1>Development board</h1>
        <div className="muted">The agents build each slice and coordinate among themselves: review findings and failing tests go back to the developers automatically. You're asked only when automatic fixes don't solve it. Code goes to <span className="mono">app/</span> with a git commit per step.</div></div>
      {planned && done < slices.length && <button className={'btn' + (p.autopilot ? ' outlined' : '')} onClick={toggleAll} title="Develops the slices one after another in build order, stopping whenever something needs your attention">
        <Icon name={p.autopilot ? 'pause_circle' : 'fast_forward'} />{p.autopilot ? 'Stop after current slice' : 'Develop all slices'}</button>}
      <button className="btn confirm" onClick={runApp}><Icon name="play_circle" />Run app in browser</button>
      {planned && <button className="btn text" onClick={restart} title="Start the build phase again from the platform skeleton"><Icon name="restart_alt" />Restart build phase</button>}
    </div>
    <ErrorNote error={err} />
    {runMsg && <div className="alert ok"><Icon name="check_circle" color="var(--ok)" />{runMsg}{appUrl && <> <a href={appUrl} target="_blank" rel="noreferrer">Open {appUrl}</a> (sign in: admin/admin or user/user)</>}</div>}
    {p.legacy_build && <div className="alert warn"><Icon name="update" color="var(--warn)" />
      <span className="grow">This project's slices were built with the previous build pipeline (version 0.1). Press <strong>Restart build phase</strong>: your approved stories and plan stay, the old code is archived, and the slices are rebuilt from the platform skeleton.</span>
      <button className="btn small" onClick={restart}>Restart build phase</button></div>}
    {!planned && <div className="alert info"><Icon name="info" />Slices appear after stage 6 (implementation planning) is approved.</div>}
    {planned && <section className="card">
      <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: 8, borderBottom: '1px solid var(--divider)' }}>
        <div className="row"><h2 className="grow">Slices in build order</h2><span className="muted">{done} of {slices.length} done</span></div>
        <Progress value={slices.length ? (done / slices.length) * 100 : 0} color="var(--ok)" />
      </div>
      {slices.length === 0 && <Empty>No slices found in <span className="mono">migration/plan/slices.yaml</span>.</Empty>}
      {slices.map((s, i) => {
        const act = s.activity
        const needsYou = !!act && ['awaiting_approval', 'failed', 'escalated'].includes(act.status)
        const working = !!act && act.status === 'running'
        const icon = s.done ? 'check_circle' : needsYou ? 'error' : working ? 'autorenew' : s.locked ? 'lock' : act ? 'pending' : 'play_circle'
        const color = s.done ? 'var(--ok)' : needsYou ? 'var(--warn)' : s.locked ? 'var(--text-muted)' : 'var(--text-accent)'
        const status = s.done ? 'Done'
          : needsYou ? `Needs you: ${short(act!.attention) || (act!.status === 'failed' ? 'the agent run failed' : 'waiting for approval')}`
          : working ? (act!.fixing ? `Fixing what verification or review found · ${WHAT[act!.stage]}` : WHAT[act!.stage] ? WHAT[act!.stage][0].toUpperCase() + WHAT[act!.stage].slice(1) : 'Working') + (act!.started_at ? ` · running ${since(act!.started_at)}` : '')
          : act ? 'Paused: nothing is running. Press Continue to pick up where it stopped.' : s.locked ? `Waiting for ${s.depends_on.join(', ')}` : 'Ready'
        const showStories = working || needsYou || !!expanded[s.id]
        return <div key={s.id} className="list-row" style={{ flexWrap: 'wrap', background: working || needsYou ? 'var(--surface-selected)' : undefined }}>
          <span className="caption muted" style={{ width: 20 }}>{i}</span>
          <Icon name={icon} color={color} />
          <div style={{ flex: '1 1 260px', minWidth: 0 }}>
            <div><span className="mono" style={{ color: 'var(--text-accent)' }}>{s.id}</span> · {s.title}</div>
            <div className="caption" style={{ color: needsYou ? 'var(--warn)' : 'var(--text-muted)' }}>{status}</div>
          </div>
          {s.stories.length > 0 && !working && !needsYou && <button className="btn small text" onClick={() => setExpanded({ ...expanded, [s.id]: !expanded[s.id] })} aria-expanded={showStories}>
            {s.stories.length} {s.stories.length === 1 ? 'story' : 'stories'}<Icon name={expanded[s.id] ? 'expand_less' : 'expand_more'} size={16} /></button>}
          {!s.done && !s.locked && !act && <button className="btn small" onClick={() => develop(s)}>Develop</button>}
          {act && !working && act.status !== 'awaiting_approval' && act.status !== 'escalated' && <button className="btn small" onClick={() => cont(s)}><Icon name="play_arrow" />Continue</button>}
          {act && (needsYou || working) && <button className={'btn small' + (needsYou ? '' : ' outlined')} onClick={() => setOpen({ slice: s, stage: act.stage })}>{act.status === 'failed' ? 'View log' : needsYou ? 'Review' : 'View log'}</button>}
          {showStories && s.stories.length > 0 && <ul style={{ flexBasis: '100%', margin: '2px 0 4px 52px', padding: 0, listStyle: 'none', display: 'flex', flexDirection: 'column', gap: 4 }}>
            {s.stories.map(id => <li key={id} className="row" style={{ gap: 8, alignItems: 'center' }}>
              <Icon name={s.done ? 'check' : working || needsYou ? 'radio_button_checked' : 'radio_button_unchecked'} size={16}
                color={s.done ? 'var(--ok)' : working || needsYou ? 'var(--text-accent)' : 'var(--text-muted)'} />
              <span className="mono caption" style={{ color: 'var(--text-accent)' }}>{id}</span>
              <span style={{ fontWeight: working || needsYou ? 500 : 400 }}>{byId[id]?.title || 'story file not found'}</span>
            </li>)}
          </ul>}
        </div>
      })}
      {backlog.length > 0 && <div className="card-body" style={{ borderTop: '1px solid var(--divider)' }}>
        <div className="row" style={{ marginBottom: 8 }}><Icon name="inventory_2" color="var(--text-accent)" /><strong className="grow">Project backlog ({backlog.length})</strong></div>
        <div className="caption muted" style={{ marginBottom: 8 }}>Project-wide items from the reviews (CI, scanners, configuration). They don't block slices; they're handled once at release (stage 10) or by you. File: <span className="mono">migration/backlog.yaml</span></div>
        <ul style={{ margin: 0, padding: 0, listStyle: 'none', display: 'flex', flexDirection: 'column', gap: 4 }}>{backlog.map((b, i) =>
          <li key={i}><span className="caption muted">{b.severity || ''}</span> {b.title}{b.from ? <span className="caption muted"> · {b.from}</span> : null}</li>)}</ul>
      </div>}
      {unassigned.length > 0 && <div className="card-body" style={{ borderTop: '1px solid var(--divider)' }}>
        <div className="row" style={{ marginBottom: 8 }}><Icon name="warning" color="var(--warn)" /><strong className="grow">Stories not in any slice ({unassigned.length})</strong></div>
        <div className="caption muted" style={{ marginBottom: 8 }}>The plan doesn't build these. Request changes on stage 6 if they should be included.</div>
        <ul style={{ margin: 0, padding: 0, listStyle: 'none', display: 'flex', flexDirection: 'column', gap: 4 }}>{unassigned.map(st =>
          <li key={st.id}><span className="mono caption" style={{ color: 'var(--text-accent)' }}>{st.id}</span> · {st.title}</li>)}</ul>
      </div>}
    </section>}
    {open && <SliceStagePanel pid={pid} slice={open.slice} stage={stageInfo(open.stage)} onClose={() => setOpen(null)} onRetry={() => develop(open.slice)} />}
  </Page>
}

function SliceStagePanel({ pid, slice, stage, onClose, onRetry }: { pid: string; slice: Slice; stage: Stage; onClose: () => void; onRetry: () => void }) {
  const [runId, setRunId] = useState<number | null | undefined>(undefined)
  if (runId === undefined) {
    api.get<{ id: number; stage: number; scope: string }[]>(`/api/projects/${pid}/runs?stage=${stage.stage}&scope=${encodeURIComponent(slice.id)}`)
      .then(r => setRunId(r.length ? r[r.length - 1].id : null)).catch(() => setRunId(null))
    return null
  }
  return <StagePanel pid={pid} stage={{ ...stage, status: slice.stages[stage.stage], run: null }} scope={slice.id} runId={runId} onClose={onClose} onRun={onRetry} />
}

