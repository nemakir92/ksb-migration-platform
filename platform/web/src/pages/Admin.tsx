import { useEffect, useState } from 'react'
import { api, Settings } from '../api'
import { Page, providerLabel, useApp } from '../components/Shell'
import { ErrorNote, Icon } from '../components/ui'

import Usage from './Usage'

export default function Admin() {
  const { reloadSettings } = useApp()
  const [s, setS] = useState<Settings | null>(null)
  const [tab, setTab] = useState('brand')
  const [apiKey, setApiKey] = useState('')
  const [msg, setMsg] = useState<string | null>(null)
  const [err, setErr] = useState<string | null>(null)
  useEffect(() => { api.get<Settings>('/api/settings').then(setS) }, [])
  if (!s) return <Page trail="Platform admin"><span /></Page>
  const save = async (body: Partial<Settings> & { anthropic_api_key?: string }) => {
    setErr(null)
    try { setS(await api.put<Settings>('/api/settings', body)); setMsg('Saved.'); reloadSettings() } catch (e) { setErr((e as Error).message) }
  }
  const onLogo = (f: File | null) => {
    if (!f) return
    const r = new FileReader()
    r.onload = () => { try { localStorage.setItem('ksb-logo', String(r.result)); setMsg('Logo saved for this browser.'); location.reload() } catch { setErr('Logo too large for browser storage; use a smaller SVG or PNG.') } }
    r.readAsDataURL(f)
  }
  return <Page trail={<>Platform / <strong style={{ color: 'var(--text-body)' }}>Platform admin</strong></>}>
    <div className="page-head"><div className="grow"><h1>Platform admin</h1><div className="muted">Settings for every project on this installation.</div></div></div>
    <ErrorNote error={err} />
    {msg && <div className="alert ok"><Icon name="check_circle" color="var(--ok)" />{msg}</div>}
    <section className="card">
      <div className="tabs" role="tablist">{[['brand', 'Branding'], ['agents', 'AI provider'], ['usage', 'Usage'], ['version', 'Version']].map(([k, l]) =>
        <button key={k} role="tab" aria-selected={tab === k} className={'tab' + (tab === k ? ' on' : '')} onClick={() => setTab(k)}>{l}</button>)}</div>
      <div className="card-body" style={{ display: 'flex', flexDirection: 'column', gap: 14, maxWidth: 720 }}>
        {tab === 'brand' && <>
          <label className="field">Organisation<input type="text" value={s.org_name} onChange={e => setS({ ...s, org_name: e.target.value })} /></label>
          <label className="field">Platform name<input type="text" value={s.platform_name} onChange={e => setS({ ...s, platform_name: e.target.value })} /></label>
          <label className="field">Default theme for new users<select value={s.default_theme} onChange={e => setS({ ...s, default_theme: e.target.value })}>
            <option value="system">Follow the operating system</option><option value="light">Light</option><option value="dark">Dark</option></select></label>
          <div><button className="btn" onClick={() => save({ org_name: s.org_name, platform_name: s.platform_name, default_theme: s.default_theme })}>Save branding</button></div>
          <label className="field">Logo (SVG or PNG, replaces the wordmark; stored in this browser in v0.1)<input type="file" accept=".svg,.png" onChange={e => onLogo(e.target.files?.[0] ?? null)} /></label>
          <div><button className="btn text" onClick={() => { try { localStorage.removeItem('ksb-logo') } catch { /* ignore */ } location.reload() }}>Remove logo</button></div>
        </>}
        {tab === 'agents' && <>
          <span className="muted">How agents reach Claude. Current: <strong>{providerLabel(s.provider)}</strong></span>
          {[['claude_code', 'Claude Code login (recommended)', 'Uses Claude Code on this machine, signed in with your own company Claude account. For one person running the platform on their own machine.'],
            ['api_key', 'Company API key', 'For a shared server. Uses an ANTHROPIC_API_KEY from the Claude Console.'],
            ['mock', 'Simulated agents', 'No AI. Writes placeholder outputs so you can try the workflow.']].map(([k, l, d]) =>
            <label key={k} className="row" style={{ alignItems: 'flex-start', border: '1px solid var(--divider)', borderRadius: 4, padding: 10, background: s.provider === k ? 'var(--surface-selected)' : undefined }}>
              <input type="radio" name="prov" checked={s.provider === k} onChange={() => save({ provider: k })} style={{ marginTop: 3 }} />
              <span className="grow"><strong>{l}</strong><div className="caption muted">{d}</div></span></label>)}
          {s.provider === 'api_key' && <label className="field">ANTHROPIC_API_KEY {s.has_api_key ? '(saved)' : ''}
            <input type="password" value={apiKey} onChange={e => setApiKey(e.target.value)} placeholder="sk-ant-…" />
            <button className="btn small" style={{ alignSelf: 'flex-start', marginTop: 6 }} onClick={() => save({ anthropic_api_key: apiKey })}>Save key</button></label>}
          <label className="field">Model for every agent (leave empty to use each agent's own model)
            <select value={s.model_override} onChange={e => save({ model_override: e.target.value })}>
              <option value="">Per agent, from its Markdown file (Sonnet; Opus for target architecture and review)</option>
              <option value="sonnet">Sonnet for every agent</option><option value="haiku">Haiku for every agent (cheapest; weaker results)</option>
              <option value="opus">Opus for every agent (most tokens)</option></select></label>
          <label className="field">Human approval
            <select value={s.approval_mode} onChange={e => save({ approval_mode: e.target.value })}>
              <option value="plan">One checkpoint: review the stories and plan (stage 6), then build all slices (recommended)</option>
              <option value="none">Fully automatic: agents coordinate; a person only when automatic fixes fail</option>
              <option value="every">Approve every stage</option></select></label>
          <label className="field">Effort (how much the model thinks before acting)
            <select value={s.effort} onChange={e => save({ effort: e.target.value })}>
              <option value="low">Low (fewest tokens)</option><option value="medium">Medium (recommended)</option>
              <option value="high">High</option><option value="">Claude Code default</option></select></label>
          <label className="field">Stage time limit (minutes)<input type="text" value={s.stage_timeout_minutes} onChange={e => setS({ ...s, stage_timeout_minutes: e.target.value })}
            onBlur={() => save({ stage_timeout_minutes: s.stage_timeout_minutes })} /></label>
        </>}
        {tab === 'usage' && <Usage />}
        {tab === 'version' && <>
          <div><strong>Platform v{s.version}</strong></div>
          <span className="muted">Update by pulling the new release of the repository and restarting. Projects keep the framework files they ran with in their git history.</span>
        </>}
      </div>
    </section>
  </Page>
}
