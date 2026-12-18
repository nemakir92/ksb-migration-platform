import { createContext, ReactNode, useContext, useEffect, useState } from 'react'
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'
import { api, Project, Settings } from '../api'
import { Icon } from './ui'

type Ctx = { settings: Settings | null; reloadSettings: () => void; openProject: Project | null; setOpenProjectId: (id: string | null) => void; taskCount: number; refreshTasks: () => void }
const AppCtx = createContext<Ctx>({} as Ctx)
export const useApp = () => useContext(AppCtx)

function readTheme(def: string) {
  try { const t = localStorage.getItem('ksb-theme'); if (t) return t } catch { /* storage unavailable */ }
  if (def === 'dark' || def === 'light') return def
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

export function AppProvider({ children }: { children: ReactNode }) {
  const [settings, setSettings] = useState<Settings | null>(null)
  const [openId, setOpenId] = useState<string | null>(() => { try { return localStorage.getItem('ksb-open-project') } catch { return null } })
  const [openProject, setOpenProject] = useState<Project | null>(null)
  const [taskCount, setTaskCount] = useState(0)
  const reloadSettings = () => api.get<Settings>('/api/settings').then(s => {
    setSettings(s)
    document.title = `${s.org_name} ${s.platform_name}`
    document.documentElement.setAttribute('data-theme', readTheme(s.default_theme))
  }).catch(() => undefined)
  const refreshTasks = () => api.get<{ approvals: unknown[]; questions: unknown[] }>('/api/tasks')
    .then(t => setTaskCount(t.approvals.length + t.questions.length)).catch(() => undefined)
  useEffect(() => { reloadSettings(); refreshTasks(); const i = setInterval(refreshTasks, 5000); return () => clearInterval(i) }, [])
  useEffect(() => {
    try { openId ? localStorage.setItem('ksb-open-project', openId) : localStorage.removeItem('ksb-open-project') } catch { /* ignore */ }
    if (!openId) { setOpenProject(null); return }
    api.get<Project>(`/api/projects/${openId}`).then(setOpenProject).catch(() => setOpenId(null))
  }, [openId])
  return <AppCtx.Provider value={{ settings, reloadSettings, openProject, setOpenProjectId: setOpenId, taskCount, refreshTasks }}>{children}</AppCtx.Provider>
}

function NavItem({ to, icon, label, collapsed, count, disabled }: { to: string; icon: string; label: string; collapsed: boolean; count?: number; disabled?: boolean }) {
  return <NavLink to={to} end className={({ isActive }) => 'navlink' + (isActive ? ' active' : '') + (disabled ? ' disabled' : '')} title={label}>
    <Icon name={icon} />
    {!collapsed && <span className="grow">{label}</span>}
    {!collapsed && !!count && <span className="badge">{count}</span>}
    {collapsed && !!count && <span className="dot" style={{ position: 'absolute', top: 6, right: 10, background: 'var(--nav-accent)' }} />}
    {!collapsed && disabled && <span className="caption muted">v0.2</span>}
  </NavLink>
}

export function Sidebar() {
  const { settings, openProject, setOpenProjectId, taskCount } = useApp()
  const [collapsed, setCollapsed] = useState(() => { try { return localStorage.getItem('ksb-nav') === 'collapsed' } catch { return false } })
  const nav = useNavigate()
  const toggle = () => { const c = !collapsed; setCollapsed(c); try { localStorage.setItem('ksb-nav', c ? 'collapsed' : 'open') } catch { /* ignore */ } }
  const p = openProject
  const approved = p?.stages?.filter(s => s.status === 'approved' && !s.per_slice).length ?? 0
  const initials = p ? p.name.split(/\s+/).map(w => w[0]).join('').slice(0, 2).toUpperCase() : ''
  return <nav className={'nav' + (collapsed ? ' collapsed' : '')} aria-label="Main">
    <div className="brand">
      {!collapsed && <Link to="/" style={{ display: 'flex', flexDirection: 'column', padding: '0 8px' }}>
        {logoUrl() ? <img src={logoUrl()!} alt={settings?.org_name} /> : <span className="org">{settings?.org_name ?? 'KSB'}</span>}
        <span className="caption muted">{settings?.platform_name ?? 'Migration Platform'}</span>
      </Link>}
      <button className="iconbtn" onClick={toggle} aria-label={collapsed ? 'Expand navigation' : 'Collapse navigation'} title={collapsed ? 'Expand navigation' : 'Collapse navigation'}>
        <Icon name={collapsed ? 'left_panel_open' : 'left_panel_close'} /></button>
    </div>
    {p ? <div className="project-card">
      <Link to={`/p/${p.id}`} title={`${p.name} · ${approved} of 7 analysis stages approved`}>
        <span className="avatar-sq">{initials}</span>
        {!collapsed && <span style={{ display: 'flex', flexDirection: 'column', minWidth: 0 }}>
          <span className="ellipsis" style={{ fontWeight: 500, fontSize: 13 }}>{p.name}</span>
          <span className="caption muted">Mendix {p.mendix_version ?? '…'}</span></span>}
      </Link>
      {!collapsed && <button className="iconbtn" style={{ color: 'var(--text-muted)' }} aria-label="Close project" title="Close project"
        onClick={() => { setOpenProjectId(null); nav('/') }}><Icon name="close" size={18} /></button>}
    </div> : !collapsed && <Link to="/" className="navlink" style={{ border: '1px dashed var(--divider)' }}>
      <Icon name="folder_open" /><span><span className="caption" style={{ fontWeight: 500 }}>No project open</span><br /><span className="caption muted">Open one from the list</span></span></Link>}
    {p && <div>
      {collapsed ? <div className="divider" /> : <div className="section-title">This project</div>}
      <NavItem to={`/p/${p.id}`} icon="account_tree" label="Overview" collapsed={collapsed} />
      <NavItem to={`/p/${p.id}/dev`} icon="code" label="Development" collapsed={collapsed} />
      <NavItem to={`/p/${p.id}/files`} icon="folder" label="Files" collapsed={collapsed} />
      <NavItem to={`/p/${p.id}/settings`} icon="tune" label="Project settings" collapsed={collapsed} />
      <NavItem to="/x" icon="hub" label="Traceability" collapsed={collapsed} disabled />
    </div>}
    <div>
      {collapsed ? <div className="divider" /> : <div className="section-title">Workspace</div>}
      <NavItem to="/" icon="dashboard" label="All projects" collapsed={collapsed} />
      <NavItem to="/tasks" icon="task_alt" label="My tasks" collapsed={collapsed} count={taskCount} />
    </div>
    <div>
      {collapsed ? <div className="divider" /> : <div className="section-title">Platform</div>}
      <NavItem to="/agents" icon="smart_toy" label="Agents & skills" collapsed={collapsed} />
      <NavItem to="/profiles" icon="policy" label="Security profiles" collapsed={collapsed} />
      <NavItem to="/setup" icon="build" label="Setup check" collapsed={collapsed} />
    </div>
    <div style={{ marginTop: 'auto' }}>
      <NavItem to="/admin" icon="admin_panel_settings" label="Platform admin" collapsed={collapsed} />
      {!collapsed && <div className="caption muted" style={{ padding: '4px 12px' }}>Platform v{settings?.version ?? '0.1.0'} · {providerLabel(settings?.provider)}</div>}
    </div>
  </nav>
}

export function logoUrl() { try { return localStorage.getItem('ksb-logo') } catch { return null } }
export function providerLabel(p?: string) {
  return p === 'claude_code' ? 'Claude Code login' : p === 'api_key' ? 'API key' : p === 'mock' ? 'Simulated agents' : ''
}

export function Topbar({ trail }: { trail: ReactNode }) {
  const [theme, setTheme] = useState(() => document.documentElement.getAttribute('data-theme') || 'light')
  const loc = useLocation()
  useEffect(() => { setTheme(document.documentElement.getAttribute('data-theme') || 'light') }, [loc.pathname])
  const toggle = () => {
    const t = theme === 'dark' ? 'light' : 'dark'
    document.documentElement.setAttribute('data-theme', t)
    try { localStorage.setItem('ksb-theme', t) } catch { /* ignore */ }
    setTheme(t)
  }
  return <header className="topbar">
    <nav aria-label="Breadcrumb" className="grow muted">{trail}</nav>
    <button className="iconbtn" style={{ color: 'var(--text-muted)' }} onClick={toggle} aria-label={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}
      title={theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'}><Icon name={theme === 'dark' ? 'light_mode' : 'dark_mode'} /></button>
    <a className="iconbtn" style={{ color: 'var(--text-muted)' }} href="https://code.claude.com/docs" target="_blank" rel="noreferrer" aria-label="Help" title="Help"><Icon name="help" /></a>
    <span className="avatar" role="img" aria-label="You">ME</span>
  </header>
}

export function Page({ trail, children }: { trail: ReactNode; children: ReactNode }) {
  return <div className="main"><Topbar trail={trail} /><div className="content">{children}</div></div>
}
