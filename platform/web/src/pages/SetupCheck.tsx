import { useEffect, useState } from 'react'
import { api } from '../api'
import { Page } from '../components/Shell'
import { Icon } from '../components/ui'

type Item = { tool: string; pinned: string; found: string | null; required: boolean; ok: boolean; note?: string | null }
type Check = { os: string; items: Item[]; required_ok: boolean }

export default function SetupCheck() {
  const [c, setC] = useState<Check | null>(null)
  const [test, setTest] = useState<{ ok: boolean; message: string } | null>(null)
  const [busy, setBusy] = useState(false)
  const load = () => { setC(null); api.get<Check>('/api/setup-check').then(setC) }
  useEffect(load, [])
  const testClaude = async () => { setBusy(true); setTest(null); try { setTest(await api.post('/api/setup-check/test-claude')) } finally { setBusy(false) } }
  const table = (req: boolean) => <table className="t"><thead><tr><th style={{ width: '28%' }}>Tool</th><th style={{ width: '24%' }}>Needed</th><th style={{ width: '16%' }}>Found</th><th>Status</th></tr></thead>
    <tbody>{c!.items.filter(i => i.required === req).map(i => <tr key={i.tool}><td>{i.tool}</td><td>{i.pinned}</td><td className="mono">{i.found ?? '—'}</td>
      <td style={{ color: i.ok ? 'var(--ok)' : req ? 'var(--alarm)' : 'var(--text-muted)' }}>{i.ok ? 'Passed' : req ? 'Failed' : 'Not found'}{i.note && !i.ok ? <div className="caption muted">{i.note}</div> : null}</td></tr>)}</tbody></table>
  return <Page trail={<>Platform / <strong style={{ color: 'var(--text-body)' }}>Setup check</strong></>}>
    <div className="page-head"><div className="grow"><h1>Setup check</h1><div className="muted">Tools on this machine{c ? ` (${c.os})` : ''}.</div></div>
      <button className="btn outlined" onClick={testClaude} disabled={busy}><Icon name="smart_toy" />{busy ? 'Testing…' : 'Test Claude Code'}</button>
      <button className="btn" onClick={load}>Run check again</button></div>
    {test && <div className={'alert ' + (test.ok ? 'ok' : 'error')}><Icon name={test.ok ? 'check_circle' : 'error'} />{test.ok ? 'Claude Code answered. Agents can run with your login.' : test.message}</div>}
    {!c && <div className="muted">Checking…</div>}
    {c && <>
      <div className={'alert ' + (c.required_ok ? 'ok' : 'error')}><Icon name={c.required_ok ? 'check_circle' : 'warning'} />
        {c.required_ok ? 'All required tools are ready.' : 'Some required tools are missing. Agents cannot run until they are fixed.'}</div>
      <section className="card"><div className="card-head">Required</div>{table(true)}</section>
      <section className="card"><div className="card-head">Optional (building and running generated apps)</div>{table(false)}</section>
      <section className="card"><div className="card-head">Signing in Claude Code with your company account</div>
        <div className="card-body"><ol style={{ margin: 0, paddingLeft: 20, display: 'flex', flexDirection: 'column', gap: 6 }}>
          <li>Install Claude Code (see the platform README).</li>
          <li>Open a terminal and run <span className="mono">claude</span>. When asked, choose <strong>Claude account with subscription</strong> and sign in with your company account.</li>
          <li>Come back here and press <strong>Test Claude Code</strong>.</li></ol></div></section>
    </>}
  </Page>
}
