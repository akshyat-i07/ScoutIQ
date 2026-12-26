import { lazy, Suspense, useEffect, useState } from 'react'
import { ArrowLeft, ArrowLeftRight, Bookmark, ChartNoAxesCombined, ChevronRight, CircleDollarSign, ClipboardList, LayoutDashboard, PanelLeftClose, PanelLeftOpen, Radar, Search, Sparkles, Target } from 'lucide-react'
import { createPortal } from 'react-dom'
import { Link, NavLink, Outlet, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { PlayerSearch } from './components/PlayerSearch'
import { Heading, Status } from './components/Ui'
import { profileLink } from './format'
import { useComparison } from './state'
import { Dashboard } from './pages/Dashboard'
import { Explorer } from './pages/Explorer'
import { Shortlist } from './pages/Shortlist'
import { Landing } from './landing/Landing'

const ProfilePage = lazy(() => import('./pages/Profile').then((module) => ({ default: module.ProfilePage })))
const ComparisonPage = lazy(() => import('./pages/Comparison').then((module) => ({ default: module.ComparisonPage })))
const Market = lazy(() => import('./pages/Market').then((module) => ({ default: module.Market })))
const Similarity = lazy(() => import('./pages/Similarity').then((module) => ({ default: module.Similarity })))
const Recruitment = lazy(() => import('./pages/Recruitment').then((module) => ({ default: module.Recruitment })))

const workspace = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/players', label: 'Player explorer', icon: Search },
  { to: '/compare', label: 'Player comparison', icon: ArrowLeftRight },
  { to: '/market', label: 'Market intelligence', icon: CircleDollarSign },
  { to: '/shortlist', label: 'Shortlist', icon: Bookmark },
  { to: '/similarity', label: 'Player similarity', icon: Radar },
  { to: '/recruitment', label: 'Recruitment intelligence', icon: Target },
  { to: '/assistant', label: 'Recruitment assistant', icon: Sparkles },
]
const planned = [
  { to: '/reports', label: 'Scouting reports', icon: ClipboardList },
]
const groups = [
  { label: 'Workspace', links: workspace.filter(({ to }) => ['/dashboard', '/players', '/compare', '/shortlist'].includes(to)) },
  { label: 'Intelligence', links: workspace.filter(({ to }) => ['/market', '/similarity', '/recruitment', '/assistant'].includes(to)) },
  { label: 'Reports', links: planned },
]

function Layout() {
  const [collapsed, setCollapsed] = useState(() => {
    const saved = window.localStorage.getItem('scoutiq-sidebar')
    return saved === null ? window.matchMedia('(max-width: 760px)').matches : saved === 'collapsed'
  })
  const [tip, setTip] = useState<{ label: string; top: number; left: number }>()
  const { selected, issue } = useComparison()
  const { pathname } = useLocation()
  const nav = useNavigate()
  useEffect(() => { window.scrollTo(0, 0) }, [])
  function showTip(element: HTMLElement, label: string) {
    if (!collapsed) return
    const rect = element.getBoundingClientRect()
    setTip({ label, top: rect.top + rect.height / 2, left: rect.right + 10 })
  }
  const page = pathname.startsWith('/players/') ? 'Player profile'
    : [...workspace, ...planned].find((entry) => entry.to === pathname)?.label ?? 'Workspace'
  return <div className={`shell${collapsed ? ' collapsed' : ''}`}>
    <a className="skip-link" href="#main">Skip to content</a>
    <aside className="sidebar" aria-label="Workspace sidebar">
      <div className="brand">
        <Link to="/dashboard" aria-label="ScoutIQ dashboard">
          <img className="workspace-logo-full" src="/scoutiq-wordmark.svg" alt="" width="265" height="58" />
          <img className="workspace-logo-compact" src="/scoutiq-mark.svg" alt="" width="38" height="25" />
        </Link>
      </div>
      <nav aria-label="Primary" id="primary-nav" onScroll={(event) => {
        const focused = document.activeElement
        if (focused instanceof HTMLElement && event.currentTarget.contains(focused)) {
          showTip(focused, focused.getAttribute('aria-label') ?? '')
        } else setTip(undefined)
      }}>
        {groups.map((group) => <div className="nav-group" key={group.label}>
          <p>{group.label}</p>{group.links.map(({ to, label, icon: Icon }) => (
            <NavLink to={to} end={to === '/dashboard'} key={to} aria-label={label}
              onPointerEnter={event => { if (event.pointerType !== 'touch') showTip(event.currentTarget, label) }}
              onPointerLeave={() => setTip(undefined)} onFocus={event => showTip(event.currentTarget, label)}
              onBlur={() => setTip(undefined)} onClick={() => setTip(undefined)}
              onKeyDown={event => { if (event.key === 'Escape') setTip(undefined) }}
              className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}>
              <Icon size={18} aria-hidden /><span>{label}</span>{to === '/compare' && selected.length > 0 && <small>{selected.length}</small>}
            </NavLink>
          ))}
        </div>)}
      </nav>
      <div className="sidebar-bottom"><Link className="nav-link workspace-home" to="/" aria-label="Back to Home"
        onPointerEnter={event => { if (event.pointerType !== 'touch') showTip(event.currentTarget, 'Back to Home') }}
        onPointerLeave={() => setTip(undefined)} onFocus={event => showTip(event.currentTarget, 'Back to Home')}
        onBlur={() => setTip(undefined)} onKeyDown={event => { if (event.key === 'Escape') setTip(undefined) }}>
        <ArrowLeft size={18} aria-hidden /><span>Back to Home</span>
      </Link></div>
    </aside>
    {collapsed && tip && createPortal(<div className="workspace-nav-tooltip" aria-hidden="true"
      style={{ top: tip.top, left: tip.left }}>{tip.label}</div>, document.body)}
    <div className="content-column">
      <header className="topbar">
        <div className="crumb">
          <button className="icon-button" aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} aria-controls="primary-nav"
            aria-expanded={!collapsed} onClick={() => {
              setTip(undefined)
              window.localStorage.setItem('scoutiq-sidebar', collapsed ? 'expanded' : 'collapsed'); setCollapsed(!collapsed)
            }}><span className="workspace-toggle-icon" key={String(collapsed)}>{collapsed
              ? <PanelLeftOpen size={17} aria-hidden /> : <PanelLeftClose size={17} aria-hidden />}</span></button>
          <span>Workspace</span><ChevronRight size={13} aria-hidden /><strong>{page}</strong>
        </div>
        <div className="global-search"><PlayerSearch key={pathname} label="Find a player" onSelect={(row) => nav(profileLink(row))} /></div>
      </header>
      <main className="main-content" id="main" tabIndex={-1}>
        {issue && pathname !== '/compare' && <p className="compare-alert inline-error" role="alert">{issue}</p>}
        <Suspense fallback={<Status loading />}><Outlet /></Suspense>
      </main>
    </div>
  </div>
}

const Placeholder = ({ title }: { title: string }) => <><Heading title={title} /><section className="panel placeholder"><ChartNoAxesCombined size={22} aria-hidden /><p>This tool is planned for a future phase.</p></section></>

export function App() {
  return <Routes><Route index element={<Landing />} /><Route element={<Layout />}>
    <Route path="dashboard" element={<Dashboard />} />
    <Route path="players" element={<Explorer />} />
    <Route path="players/:id" element={<ProfilePage />} />
    <Route path="compare" element={<ComparisonPage />} />
    <Route path="market" element={<Market />} />
    <Route path="shortlist" element={<Shortlist />} />
    <Route path="similarity" element={<Similarity />} />
    <Route path="recruitment" element={<Recruitment key="manual" />} />
    <Route path="assistant" element={<Recruitment key="assistant" assistant />} />
    {planned.map(({ to,label }) => <Route path={to} key={to} element={<Placeholder title={label} />} />)}
    <Route path="*" element={<><Status empty="Page not found." /><Link to="/dashboard" className="inline-link">Back to dashboard</Link></>} />
  </Route></Routes>
}

