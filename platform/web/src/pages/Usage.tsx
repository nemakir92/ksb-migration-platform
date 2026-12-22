import { useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../api'
import { Icon } from '../components/ui'

type Row = { project: string; project_id: string; agent: string; agent_title: string; input: number; cached: number; output: number; cost_usd: number; calls: number }
type Summary = {
  totals: { input: number; cached: number; output: number; total: number; cost_usd: number; calls: number }
  agents: { agent: string; title: string; total: number }[]
  projects: { project: string; name: string; total: number; agents: Record<string, number> }[]
  days: { day: string; total: number }[]
  models: { model: string; total: number }[]
  table: Row[]
  backfilled: boolean
}

const SLOTS = 7 // categorical slots in fixed order; the rest fold into "Other"
const color = (i: number) => (i < SLOTS ? `var(--series-${i + 1})` : 'var(--series-other)')
const fmt = (n: number) => (n >= 1e6 ? `${(n / 1e6).toFixed(1)}M` : n >= 1e3 ? `${Math.round(n / 1e3)}k` : String(n))
const usd = (n: number) => `$${n.toFixed(n < 10 ? 2 : 0)}`

type Tip = { x: number; y: number; html: React.ReactNode } | null

/** Width of the element in CSS pixels, so charts are drawn 1:1 and text stays at its real size. */
function useWidth<T extends HTMLElement>() {
  const ref = useRef<T>(null)
  const [w, setW] = useState(800)
  useEffect(() => {
    if (!ref.current) return
    const ro = new ResizeObserver(([e]) => setW(Math.max(320, Math.floor(e.contentRect.width))))
    ro.observe(ref.current)
    return () => ro.disconnect()
  }, [])
  return [ref, w] as const
}

export default function Usage() {
  const [days, setDays] = useState<string>('30')
  const [project, setProject] = useState<string>('')
  const [data, setData] = useState<Summary | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [tip, setTip] = useState<Tip>(null)
  const [showTable, setShowTable] = useState(false)
  const query = new URLSearchParams({ ...(days ? { days } : {}), ...(project ? { project } : {}) }).toString()

  useEffect(() => { api.get<Summary>(`/api/admin/usage?${query}`).then(setData).catch(e => setErr((e as Error).message)) }, [query])

  // agent colour follows the agent (ordered by all-time total), not its rank in the current filter
  const [allAgents, setAllAgents] = useState<string[]>([])
  const [projects, setProjects] = useState<{ id: string; name: string }[]>([])
  useEffect(() => {
    api.get<Summary>('/api/admin/usage').then(d => {
      setAllAgents(d.agents.map(a => a.agent))
      setProjects(d.projects.map(p => ({ id: p.project, name: p.name })))
    }).catch(() => undefined)
  }, [])
  const slotOf = useMemo(() => Object.fromEntries(allAgents.map((a, i) => [a, i])), [allAgents])
  const agentColor = (a: string) => color(slotOf[a] ?? SLOTS)
  const titleOf = (a: string) => data?.agents.find(x => x.agent === a)?.title ?? a
  const legendAgents = allAgents.slice(0, SLOTS).filter(a => data?.agents.some(x => x.agent === a))
  const hasOther = (data?.agents ?? []).some(a => (slotOf[a.agent] ?? SLOTS) >= SLOTS)

  if (err) return <div className="alert error">{err}</div>
  if (!data) return <p className="muted">Loading…</p>
  const t = data.totals
  const cacheShare = t.total ? Math.round((t.cached / t.total) * 100) : 0
  const show = (e: React.MouseEvent, html: React.ReactNode) => setTip({ x: e.clientX + 12, y: e.clientY + 12, html })

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }} onMouseLeave={() => setTip(null)}>
      <div className="row" style={{ gap: 12, flexWrap: 'wrap', alignItems: 'end' }}>
        <label className="field" style={{ minWidth: 160 }}>Period
          <select value={days} onChange={e => setDays(e.target.value)}>
            <option value="7">Last 7 days</option><option value="30">Last 30 days</option><option value="90">Last 90 days</option><option value="">All time</option>
          </select></label>
        <label className="field" style={{ minWidth: 220 }}>Project
          <select value={project} onChange={e => setProject(e.target.value)}>
            <option value="">All projects</option>{projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select></label>
        <span className="grow" />
        <a className="btn small outlined" href={`/api/admin/usage.csv?${query}`}><Icon name="download" />Export CSV</a>
      </div>

      <div className="stat-tiles">
        <div className="stat-tile"><div className="caption muted">Tokens</div><div className="v">{fmt(t.total)}</div></div>
        <div className="stat-tile"><div className="caption muted">New input</div><div className="v">{fmt(t.input)}</div></div>
        <div className="stat-tile" title="Re-read from the prompt cache; much cheaper than new input"><div className="caption muted">From cache</div><div className="v">{fmt(t.cached)} <span className="caption muted">{cacheShare}%</span></div></div>
        <div className="stat-tile"><div className="caption muted">Output</div><div className="v">{fmt(t.output)}</div></div>
        <div className="stat-tile" title="Claude Code's cost estimate at API prices. On a subscription this isn't billed; it shows relative effort."><div className="caption muted">Cost estimate (API prices)</div><div className="v">{usd(t.cost_usd)}</div></div>
        <div className="stat-tile"><div className="caption muted">Agent calls</div><div className="v">{t.calls}</div></div>
      </div>

      {t.total === 0 ? <p className="muted">No token usage in this period yet.</p> : <>
        <section>
          <h3 style={{ margin: '0 0 4px' }}>Tokens per project, by agent</h3>
          <div className="viz-legend">{legendAgents.map(a => <span key={a}><span className="viz-swatch" style={{ background: agentColor(a) }} />{titleOf(a)}</span>)}
            {hasOther && <span><span className="viz-swatch" style={{ background: 'var(--series-other)' }} />Other agents</span>}</div>
          <StackedBars rows={data.projects.map(p => ({ label: p.name, total: p.total, parts: Object.entries(p.agents).sort((a, b) => (slotOf[a[0]] ?? 99) - (slotOf[b[0]] ?? 99)) }))}
            colorOf={agentColor} titleOf={titleOf} onTip={show} />
        </section>

        <section>
          <h3 style={{ margin: '0 0 8px' }}>Tokens per agent</h3>
          <StackedBars rows={data.agents.map(a => ({ label: a.title, total: a.total, parts: [[a.agent, a.total]] as [string, number][] }))}
            colorOf={() => 'var(--series-1)'} titleOf={titleOf} onTip={show} />
        </section>

        {data.days.length > 1 && <section>
          <h3 style={{ margin: '0 0 8px' }}>Tokens per day</h3>
          <DayBars days={data.days} onTip={show} />
        </section>}

        <section>
          <button className="btn small text" onClick={() => setShowTable(!showTable)} aria-expanded={showTable}>
            <Icon name={showTable ? 'expand_less' : 'table_rows'} />{showTable ? 'Hide table' : 'Show as table'}</button>
          {showTable && <div style={{ overflowX: 'auto' }}><table className="table" style={{ width: '100%', fontSize: 13 }}>
            <thead><tr><th style={{ textAlign: 'left' }}>Project</th><th style={{ textAlign: 'left' }}>Agent</th><th>New input</th><th>Cache</th><th>Output</th><th>Total</th><th>Cost est.</th><th>Calls</th></tr></thead>
            <tbody>{data.table.map(r => <tr key={r.project_id + r.agent}>
              <td>{r.project}</td><td>{r.agent_title}</td><td align="right">{fmt(r.input)}</td><td align="right">{fmt(r.cached)}</td>
              <td align="right">{fmt(r.output)}</td><td align="right">{fmt(r.input + r.cached + r.output)}</td><td align="right">{usd(r.cost_usd)}</td><td align="right">{r.calls}</td></tr>)}</tbody>
          </table></div>}
        </section>
        {data.models.length > 0 && <p className="caption muted">By model: {data.models.map(m => `${m.model} ${fmt(m.total)}`).join(' · ')}</p>}
        {data.backfilled && <p className="caption muted">Runs from before this view existed count the build fixer's tokens under the stage it repaired.</p>}
      </>}
      {tip && <div className="viz-tip" style={{ left: tip.x, top: tip.y }}>{tip.html}</div>}
    </div>
  )
}

function StackedBars({ rows, colorOf, titleOf, onTip }: {
  rows: { label: string; total: number; parts: [string, number][] }[]
  colorOf: (a: string) => string; titleOf: (a: string) => string; onTip: (e: React.MouseEvent, html: React.ReactNode) => void
}) {
  const [ref, width] = useWidth<HTMLDivElement>()
  const max = Math.max(1, ...rows.map(r => r.total))
  const LABEL = Math.min(220, Math.round(width * 0.3)), BAR = 16, GAP = 14
  const W = Math.max(120, width - LABEL - 60)
  const h = rows.length * (BAR + GAP)
  return (
    <div ref={ref}><svg width={width} height={h} role="img" aria-label="Horizontal bar chart" style={{ overflow: 'visible', display: 'block' }}>
      {rows.map((r, i) => {
        const y = i * (BAR + GAP)
        let x = LABEL
        const segs = r.parts.filter(([, v]) => v > 0)
        return <g key={r.label}>
          <text x={LABEL - 8} y={y + BAR / 2 + 4} textAnchor="end" fontSize="12" fill="var(--text-body)">{r.label.length > Math.floor(LABEL / 7) ? r.label.slice(0, Math.floor(LABEL / 7) - 1) + '…' : r.label}</text>
          {segs.map(([a, v], j) => {
            const w = Math.max(1, (v / max) * W - (j < segs.length - 1 ? 2 : 0)) // 2px surface gap between segments
            const last = j === segs.length - 1
            const el = <g key={a}>
              <rect x={x} y={y} width={w} height={BAR} fill={colorOf(a)} rx={last ? 4 : 0} />
              {last && w > 4 && <rect x={x} y={y} width={Math.min(4, w)} height={BAR} fill={colorOf(a)} />}
              <rect x={x} y={y - GAP / 2} width={Math.max(w, 6)} height={BAR + GAP} fill="transparent"
                onMouseMove={e => onTip(e, <><strong>{r.label}</strong><br /><span className="viz-swatch" style={{ background: colorOf(a) }} />{titleOf(a)}: {v.toLocaleString()} tokens ({Math.round((v / r.total) * 100)}%)</>)} />
            </g>
            x += w + 2
            return el
          })}
          <text x={LABEL + (r.total / max) * W + 8} y={y + BAR / 2 + 4} fontSize="12" fill="var(--text-muted)">{fmt(r.total)}</text>
        </g>
      })}
    </svg></div>
  )
}

function DayBars({ days, onTip }: { days: { day: string; total: number }[]; onTip: (e: React.MouseEvent, html: React.ReactNode) => void }) {
  const [ref, width] = useWidth<HTMLDivElement>()
  const max = Math.max(1, ...days.map(d => d.total))
  const W = width - 50, H = 160, n = days.length, bw = Math.max(4, Math.min(28, W / n - 4))
  const every = Math.max(1, Math.ceil(n / Math.floor(W / 56)))  // a date label at most every ~56px
  return (
    <div ref={ref}><svg width={width} height={H + 24} role="img" aria-label="Tokens per day" style={{ display: 'block' }}>
      <line x1={40} x2={W + 40} y1={H} y2={H} stroke="var(--divider)" />
      <text x={36} y={10} textAnchor="end" fontSize="11" fill="var(--text-muted)">{fmt(max)}</text>
      <line x1={40} x2={W + 40} y1={6} y2={6} stroke="var(--divider)" strokeDasharray="2 4" />
      {days.map((d, i) => {
        const x = 40 + (i + 0.5) * (W / n) - bw / 2
        const h = Math.max(1, (d.total / max) * (H - 8))
        return <g key={d.day}>
          <rect x={x} y={H - h} width={bw} height={h} rx={Math.min(4, bw / 2)} fill="var(--series-1)" />
          <rect x={x} y={H - Math.min(h, 4)} width={bw} height={Math.min(h, 4)} fill="var(--series-1)" />
          <rect x={x - 2} y={0} width={bw + 4} height={H} fill="transparent"
            onMouseMove={e => onTip(e, <><strong>{d.day}</strong><br />{d.total.toLocaleString()} tokens</>)} />
          {(i % every === 0 || i === n - 1) && <text x={x + bw / 2} y={H + 16} textAnchor="middle" fontSize="11" fill="var(--text-muted)">{d.day.slice(5)}</text>}
        </g>
      })}
    </svg></div>
  )
}
