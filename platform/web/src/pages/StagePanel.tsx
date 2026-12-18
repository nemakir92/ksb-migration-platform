import { useEffect, useRef, useState } from 'react'
import { ago, api, Run, Stage, fmtTokens } from '../api'
import { useApp } from '../components/Shell'
import { ErrorNote, Icon, Modal, StatusLabel } from '../components/ui'

type Props = { pid: string; stage: Stage; onClose: () => void; onRun: (n: number) => void; scope?: string; runId?: number | null }

/** Side panel for one stage run: agent log, output files, and the human gate. */
export default function StagePanel({ pid, stage, onClose, onRun, scope = 'project', runId }: Props) {
  const id = runId ?? stage.run?.id ?? null
  const [run, setRun] = useState<Run | null>(null)
  const [comment, setComment] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [file, setFile] = useState<{ path: string; content: string } | null>(null)
  const logRef = useRef<HTMLPreElement>(null)
  const { refreshTasks } = useApp()

  useEffect(() => {
    if (!id) { setRun(null); return }
    let stop = false
    const load = () => api.get<Run>(`/api/runs/${id}`).then(r => { if (!stop) setRun(r) }).catch(() => undefined)
    load()
    const i = setInterval(load, 2000)
    return () => { stop = true; clearInterval(i) }
  }, [id])
  useEffect(() => { if (logRef.current) logRef.current.scrollTop = logRef.current.scrollHeight }, [run?.log])

  const decide = async (kind: 'approve' | 'request-changes') => {
    if (!run) return
    setBusy(true); setError(null)
    try {
      await api.post(`/api/runs/${run.id}/${kind}`, { comment })
      setComment(''); refreshTasks(); onClose()
    } catch (e) { setError((e as Error).message) } finally { setBusy(false) }
  }
  const openFile = async (path: string) => {
    try { setFile(await api.get(`/api/projects/${pid}/file?path=${encodeURIComponent(path)}`)) } catch (e) { setError((e as Error).message) }
  }
  const status = run?.status ?? stage.status
  const canRun = scope === 'project' && (['not_started', 'failed', 'escalated'].includes(status)
    || (stage.stage === 0 && ['approved', 'awaiting_approval'].includes(status)))
  const canRetrySlice = scope !== 'project' && ['failed', 'escalated'].includes(status)
  const retrySlice = async () => {
    try { await api.post(`/api/projects/${pid}/slices/${encodeURIComponent(scope)}/develop`, {}) } catch (e) { setError((e as Error).message) }
  }

  return <>
    <div className="scrim" onClick={onClose} />
    <aside className="panel" aria-label={`Stage ${stage.stage} details`}>
      <div className="panel-head">
        <div className="grow"><div className="caption muted">Stage {stage.stage}{scope !== 'project' ? ` · slice ${scope}` : ''}{run ? ` · round ${run.round} of 3` : ''}</div>
          <h2>{stage.title}</h2></div>
        <StatusLabel status={status} />
        <button className="iconbtn" aria-label="Close" onClick={onClose}><Icon name="close" /></button>
      </div>
      <div className="panel-body">
        <div className="muted">Agent <span className="mono">{stage.agent}</span> · approver: {stage.approver_role ?? '—'}{run?.provider ? ` · ${run.provider}` : ''}</div>
        {run?.tokens_in != null && <div className="muted caption" title="Input counts new tokens; cached tokens are re-read from the prompt cache and cost much less">
          <Icon name="token" /> Tokens: {fmtTokens(run.tokens_in)} input · {fmtTokens(run.tokens_cached)} cached · {fmtTokens(run.tokens_out)} output</div>}
        <ErrorNote error={error} />
        {!run && <div className="alert info"><Icon name="info" />This stage has not run yet.</div>}
        {run?.attention && run.status === 'awaiting_approval' && <div className="alert warn"><Icon name="report" color="var(--warn)" />
          <span style={{ whiteSpace: 'pre-wrap', wordBreak: 'break-word' }}><strong>Needs your attention:</strong> {run.attention}</span></div>}
        {canRetrySlice && <div><button className="btn" onClick={retrySlice}><Icon name="play_arrow" />Run again</button></div>}
        {canRun && <div><button className="btn" onClick={() => onRun(stage.stage)}><Icon name="play_arrow" />{status === 'not_started' ? 'Run stage' : stage.stage === 0 && status !== 'failed' ? 'Re-extract model' : 'Run again'}</button>
          {stage.stage === 0 && status === 'approved' && <div className="caption muted" style={{ marginTop: 6 }}>Reads the uploaded .mpk again (no AI, no tokens). Later stages are not re-run automatically.</div>}</div>}
        {run?.status === 'failed' && <div className="alert error"><Icon name="error" /><span>{run.error}</span></div>}
        {run?.revision_comment && <div className="alert info"><Icon name="edit_note" /><span><strong>Revision requested:</strong> {run.revision_comment}</span></div>}
        {run?.summary && <section><h3>Agent summary</h3><p style={{ whiteSpace: 'pre-wrap' }}>{run.summary}</p></section>}

        {run?.status === 'awaiting_approval' && <section className="card">
          <div className="card-head"><Icon name="how_to_reg" />Your decision</div>
          <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <label className="field">Comment (required when requesting changes; it is sent to the agent)
              <textarea value={comment} onChange={e => setComment(e.target.value)} /></label>
            <div className="row">
              <button className="btn confirm" disabled={busy} onClick={() => decide('approve')}><Icon name="check" />Approve</button>
              <button className="btn outlined" disabled={busy || !comment.trim()} onClick={() => decide('request-changes')}>Request changes</button>
            </div>
            <span className="caption muted">Approving records a content hash of the outputs, commits them to the project's git history, and starts the next stage.</span>
          </div></section>}

        {!!run?.files?.length && <section><h3>Outputs ({run.files.length})</h3>
          <div className="card" style={{ maxHeight: 260, overflowY: 'auto' }}>
            {run.files.map(f => <button key={f} className="list-row mono" style={{ width: '100%', border: 0, borderBottom: '1px solid var(--divider)', background: 'transparent', color: 'var(--text-accent)', cursor: 'pointer', textAlign: 'left' }}
              onClick={() => openFile(f)}><Icon name="description" size={16} />{f}</button>)}
          </div></section>}

        {!!run?.approvals?.length && <section><h3>Gate history</h3>
          {run.approvals.map((a, i) => <div key={i} className="caption">{a.decision} · {ago(a.at)}{a.content_hash ? ` · ${a.content_hash}` : ''}{a.comment ? ` · “${a.comment}”` : ''}</div>)}</section>}

        {run && <section><h3>Agent log</h3><pre className="log" ref={logRef}>{run.log || 'Waiting for output…'}</pre></section>}
      </div>
    </aside>
    {file && <Modal wide title={file.path} onClose={() => setFile(null)}><pre className="log file">{file.content}</pre></Modal>}
  </>
}
