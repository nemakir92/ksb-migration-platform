import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ago, api, Question, Run } from '../api'
import { Page, useApp } from '../components/Shell'
import { Empty, Icon } from '../components/ui'

type TaskRun = Run & { project_name: string; title: string; approver_role: string }

export default function Tasks() {
  const [data, setData] = useState<{ approvals: TaskRun[]; questions: Question[] } | null>(null)
  const [tab, setTab] = useState<'q' | 'a'>('a')
  const [answers, setAnswers] = useState<Record<number, string>>({})
  const { refreshTasks, setOpenProjectId } = useApp()
  const load = () => api.get<{ approvals: TaskRun[]; questions: Question[] }>('/api/tasks').then(setData)
  useEffect(() => { load(); const i = setInterval(load, 4000); return () => clearInterval(i) }, [])
  const [busy, setBusy] = useState(false)
  const done = () => { load(); refreshTasks() }
  const answer = async (q: Question) => { await api.post(`/api/questions/${q.id}/answer`, { answer: answers[q.id] }); done() }
  const accept = async (q: Question) => { await api.post(`/api/questions/${q.id}/accept`, {}); done() }
  const acceptAll = async () => {
    const n = data?.questions.length ?? 0
    if (!window.confirm(`Accept the agents' recommendation for all ${n} open questions? Questions without a recommendation are delegated to the agents. Every choice is recorded in docs/decisions.md.`)) return
    setBusy(true); try { await api.post('/api/questions/accept-all', {}) } finally { setBusy(false); done() }
  }
  const opts = (q: Question): string[] => { try { return q.options ? JSON.parse(q.options) : [] } catch { return [] } }
  return <Page trail={<>Workspace / <strong style={{ color: 'var(--text-body)' }}>My tasks</strong></>}>
    <div><h1>My tasks</h1><div className="muted">Stage approvals and questions the agents could not answer from evidence.</div></div>
    <section className="card" style={{ maxWidth: 1100 }}>
      <div className="tabs" role="tablist">
        <button role="tab" aria-selected={tab === 'a'} className={'tab' + (tab === 'a' ? ' on' : '')} onClick={() => setTab('a')}>Approvals · {data?.approvals.length ?? 0}</button>
        <button role="tab" aria-selected={tab === 'q'} className={'tab' + (tab === 'q' ? ' on' : '')} onClick={() => setTab('q')}>Questions · {data?.questions.length ?? 0}</button>
      </div>
      {tab === 'a' && (data?.approvals.length ? data.approvals.map(r =>
        <Link key={r.id} to={`/p/${r.project_id}${r.scope === 'project' ? '' : '/dev'}`} onClick={() => setOpenProjectId(r.project_id)} className="list-row" style={{ color: 'inherit', textDecoration: 'none' }}>
          <Icon name="fact_check" color="var(--warn)" />
          <span className="grow"><strong>Stage {r.stage} · {r.title}</strong>{r.scope !== 'project' && <> · slice {r.scope}</>}
            <div className="caption muted">{r.project_name} · approver: {r.approver_role} · round {r.round}</div></span>
          <span className="caption muted">{ago(r.finished_at)}</span>
        </Link>) : <Empty>Nothing waiting for approval.</Empty>)}
      {tab === 'q' && !!data?.questions.length && <div className="list-row" style={{ background: 'var(--surface-subtle, transparent)' }}>
        <Icon name="auto_awesome" color="var(--text-accent)" />
        <span className="grow caption">Each question carries the agent's recommendation, based on the Mendix model. Accept one, pick an alternative, or write your own answer.</span>
        <button className="btn small outlined" disabled={busy} onClick={acceptAll}><Icon name="done_all" />Accept all recommendations</button>
      </div>}
      {tab === 'q' && (data?.questions.length ? data.questions.map(q =>
        <div key={q.id} className="list-row" style={{ alignItems: 'flex-start' }}>
          <Icon name="help" color="var(--warn)" />
          <div className="grow" style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            <strong>{q.text}</strong><span className="caption muted">{q.project_name}</span>
            {q.recommendation ? <div className="alert info" style={{ alignItems: 'flex-start' }}><Icon name="recommend" />
              <span className="grow"><strong>Recommended:</strong> {q.recommendation}
                {q.rationale && <div className="caption muted" style={{ marginTop: 4 }}>Why: {q.rationale}</div>}</span>
              <button className="btn small" onClick={() => accept(q)}><Icon name="check" />Accept</button></div>
              : <div className="row" style={{ gap: 8, alignItems: 'center' }}><span className="caption muted grow">No recommendation (asked by an earlier version).</span>
                <button className="btn small outlined" onClick={() => accept(q)} title="The agents choose what the model supports best, keep today's behaviour where unsure, and record it as an assumption"><Icon name="smart_toy" />Let the agents decide</button></div>}
            {opts(q).length > 0 && <div className="row" style={{ gap: 6, flexWrap: 'wrap' }}><span className="caption muted">Alternatives:</span>
              {opts(q).map(o => <button key={o} className="btn small outlined" onClick={() => setAnswers({ ...answers, [q.id]: o })}>{o}</button>)}</div>}
            <textarea aria-label="Your answer" placeholder="Or write your own answer; it is recorded as a decision and given to later stages" value={answers[q.id] ?? ''} onChange={e => setAnswers({ ...answers, [q.id]: e.target.value })} rows={2} />
            <div><button className="btn small" disabled={!answers[q.id]?.trim()} onClick={() => answer(q)}>Send answer</button></div>
          </div>
        </div>) : <Empty>No open questions.</Empty>)}
    </section>
  </Page>
}
