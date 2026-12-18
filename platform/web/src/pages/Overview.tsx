import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, Project, Stage, fmtTokens } from '../api'
import { Page } from '../components/Shell'
import { ErrorNote, Icon, Progress, STATUS } from '../components/ui'
import StagePanel from './StagePanel'
import { useProject } from './useProject'

const ICONS: Record<number, string> = { 0: 'manage_search', 1: 'assignment', 2: 'account_tree', 3: 'architecture', 4: 'list_alt', 5: 'design_services',
  6: 'event_note', 7: 'code', 8: 'verified', 9: 'rate_review', 10: 'rocket_launch', 11: 'swap_horiz', 12: 'monitoring' }

function sliceStatus(p: Project, stage: number) {
  const sl = p.slices || []
  if (!sl.length) return 'not_started'
  const st = sl.map(s => s.stages[String(stage)])
  if (st.includes('running')) return 'running'
  if (st.includes('awaiting_approval')) return 'awaiting_approval'
  if (st.includes('failed')) return 'failed'
  if (st.every(x => x === 'approved')) return 'approved'
  return 'not_started'
}

export default function Overview() {
  const { pid, project: p, error } = useProject()
  const [sel, setSel] = useState<Stage | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  if (!p) return <Page trail="Project"><ErrorNote error={error} /></Page>
  const stages = (p.stages || []).map(s => s.per_slice ? { ...s, status: sliceStatus(p, s.stage) } : s)
  const approved = stages.filter(s => s.status === 'approved').length
  const slicesDone = (p.slices || []).length > 0 && (p.slices || []).every(s => s.done)
  const buildPhase = stages.find(s => s.stage === 6)?.status === 'approved' && !slicesDone
  const next = buildPhase ? undefined : stages.find(s => !s.per_slice && s.status !== 'approved')
  const openQ = (p.questions || []).filter(q => q.status === 'open')
  const lane = (from: number, to: number) => stages.filter(s => s.stage >= from && s.stage <= to)
  const runStage = async (n: number) => {
    setActionError(null)
    try { await api.post(`/api/projects/${pid}/stages/${n}/run`) } catch (e) { setActionError((e as Error).message) }
  }
  return <Page trail={<>{p.name} / <strong style={{ color: 'var(--text-body)' }}>Overview</strong></>}>
    <div className="page-head">
      <div className="grow"><h1>{p.name}</h1>
        <div className="muted">Mendix {p.mendix_version ?? '…'} · design system {p.design_system} · security {p.security_profiles.split(',').join(', ')}</div></div>
      <Link className="btn outlined" to={`/p/${pid}/files`}><Icon name="folder" />Files</Link>
      {buildPhase && <Link className="btn" to={`/p/${pid}/dev`}><Icon name="code" />Development board</Link>}
      {next && <button className="btn" onClick={() => setSel(next)}><Icon name={next.status === 'awaiting_approval' ? 'fact_check' : 'play_arrow'} />
        {next.status === 'awaiting_approval' ? `Review stage ${next.stage}` : `Stage ${next.stage}`}</button>}
    </div>
    <ErrorNote error={actionError} />
    {openQ.length > 0 && <div className="alert info"><Icon name="help" color="var(--warn)" />
      <span className="grow">{openQ.length} open question{openQ.length > 1 ? 's' : ''} from the agents. </span><Link to="/tasks">Answer in My tasks</Link></div>}

    <section className="card" aria-label="Project lifecycle">
      <div className="card-body" style={{ display: 'flex', flexWrap: 'wrap', gap: 16, alignItems: 'center', borderBottom: '1px solid var(--divider)' }}>
        <div className="grow"><h2>Lifecycle</h2><div className="muted">{approved} of {stages.length} stages approved{buildPhase ? ' · now building slices on the Development board' : next ? ` · next gate: ${next.title}` : ''}
          {p.tokens && p.tokens.runs > 0 ? ` · tokens used: ${fmtTokens(p.tokens.input + p.tokens.cached + p.tokens.output)}` : ''}</div></div>
        {(['approved', 'awaiting_approval', 'running', 'not_started'] as const).map(k =>
          <span key={k} className="caption status"><span className="dot" style={{ background: STATUS[k].color }} />{STATUS[k].label}</span>)}
        <div style={{ flex: '1 1 100%' }}><Progress value={(approved / 15) * 100} color="var(--ok)" /></div>
      </div>
      <Lane title="Analyse and design" note="once per project" icon="travel_explore" stages={lane(0, 6)} onPick={setSel} sel={sel} />
      <div style={{ textAlign: 'center' }}><Icon name="south" color="var(--inactive)" /></div>
      <div className="loop">
        <Lane title="Build" note="for every slice: develop, verify (platform), review" icon="autorenew" stages={lane(7, 9)} onPick={() => undefined} sel={null} linkTo={`/p/${pid}/dev`} />
        <div className="caption muted" style={{ textAlign: 'center', padding: '0 0 12px' }}>
          {(p.slices || []).filter(s => s.done).length} of {(p.slices || []).length} slices done</div>
      </div>
      <div style={{ textAlign: 'center' }}><Icon name="south" color="var(--inactive)" /></div>
      <Lane title="Release" note="after all slices pass system tests" icon="flag" stages={lane(10, 12)} onPick={setSel} sel={sel} />
    </section>

    {p.inventory && <section className="card"><div className="card-head">Extracted model (stage 0)</div>
      <pre className="log" style={{ border: 0, maxHeight: 220 }}>{p.inventory}</pre></section>}

    {sel && <StagePanel pid={pid} stage={stages.find(s => s.stage === sel.stage) || sel} onClose={() => setSel(null)} onRun={runStage} />}
  </Page>
}

function Lane({ title, note, icon, stages, onPick, sel, linkTo }: { title: string; note: string; icon: string; stages: Stage[]; onPick: (s: Stage) => void; sel: Stage | null; linkTo?: string }) {
  return <>
    <div className="lane-title"><Icon name={icon} color="var(--text-accent)" /><strong>{title}</strong><span className="caption muted">{note}</span></div>
    <ol className="lane" style={{ gridTemplateColumns: `repeat(${stages.length}, minmax(110px, 1fr))`, listStyle: 'none', margin: 0 }}>
      {stages.map((s, i) => {
        const inner = <>
          <span className={'ring ' + s.status}><Icon name={s.status === 'approved' ? ICONS[s.stage] : ICONS[s.stage]} filled={s.status === 'approved'} /></span>
          <span className="caption muted">Stage {s.stage}</span>
          <span style={{ fontWeight: 500, lineHeight: 1.3 }}>{s.title}</span>
          <span className="caption" style={{ color: (STATUS[s.status] || STATUS.not_started).color }}>{(STATUS[s.status] || STATUS.not_started).label}</span>
        </>
        return <li key={s.stage} className="node">
          {i < stages.length - 1 && <span aria-hidden className={'line' + (s.status === 'approved' ? ' done' : '')} />}
          {linkTo ? <Link to={linkTo} style={{ color: 'inherit', textDecoration: 'none' }}><button tabIndex={-1}>{inner}</button></Link>
            : <button className={sel?.stage === s.stage ? 'sel' : ''} onClick={() => onPick(s)} aria-label={`Stage ${s.stage} ${s.title}: ${(STATUS[s.status] || STATUS.not_started).label}`}>{inner}</button>}
        </li>
      })}
    </ol>
  </>
}
