import { lazy, Suspense, useState } from 'react'
import { Activity, ArrowLeftRight, Bookmark, ChartNoAxesCombined, ChevronRight, CircleDollarSign, ClipboardList, LayoutDashboard, PanelLeftClose, PanelLeftOpen, Radar, Search, Sparkles, Target } from 'lucide-react'
import { Link, NavLink, Outlet, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import { PlayerSearch } from './components/PlayerSearch'
import { Heading, Status } from './components/Ui'
import { profileLink } from './format'
import { useComparison } from './state'
import { Dashboard } from './pages/Dashboard'
import { Explorer } from './pages/Explorer'
import { Shortlist } from './pages/Shortlist'

const ProfilePage = lazy(() => import('./pages/Profile').then((module) => ({ default: module.ProfilePage })))
const ComparisonPage = lazy(() => import('./pages/Comparison').then((module) => ({ default: module.ComparisonPage })))
const Market = lazy(() => import('./pages/Market').then((module) => ({ default: module.Market })))
const Similarity = lazy(() => import('./pages/Similarity').then((module) => ({ default: module.Similarity })))
const Recruitment = lazy(() => import('./pages/Recruitment').then((module) => ({ default: module.Recruitment })))

const workspace = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/players', label: 'Player explorer', icon: Search },
  { to: '/compare', label: 'Player comparison', icon: ArrowLeftRight },
  { to: '/market', label: 'Market intelligence', icon: CircleDollarSign },
  { to: '/shortlist', label: 'Shortlist', icon: Bookmark },
  { to: '/similarity', label: 'Player similarity', icon: Radar },
  { to: '/recruitment', label: 'Recruitment intelligence', icon: Target },
]
const planned = [
  { to: '/assistant', label: 'Recruitment assistant', icon: Sparkles },
  { to: '/reports', label: 'Scouting reports', icon: ClipboardList },
]

function Layout() {
  const [collapsed, setCollapsed] = useState(() => {
    const saved = window.localStorage.getItem('scoutiq-sidebar')
    return saved === null ? window.matchMedia('(max-width: 760px)').matches : saved === 'collapsed'
  })
  const { selected, issue } = useComparison()
  const { pathname } = useLocation()
  const nav = useNavigate()
  const page = pathname.startsWith('/players/') ? 'Player profile'
    : [...workspace, ...planned].find((entry) => entry.to === pathname)?.label ?? 'Workspace'
  return <div className={`shell${collapsed ? ' collapsed' : ''}`}>
    <a className="skip-link" href="#main">Skip to content</a>
    <aside className="sidebar" aria-label="Workspace sidebar">
      <div className="brand">
        <Link to="/" aria-label="ScoutIQ dashboard"><span className="brand-icon"><Target size={23} strokeWidth={2.1} aria-hidden /></span><span className="brand-copy">Scout<span>IQ</span></span></Link>
      </div>
      <nav aria-label="Primary" id="primary-nav">
        {[{ label: 'Workspace', links: workspace }, { label: 'Planned tools', links: planned }].map((group) => <div className="nav-group" key={group.label}>
          <p>{group.label}</p>{group.links.map(({ to, label, icon: Icon }) => (
            <NavLink to={to} end={to === '/'} key={to} title={collapsed ? label : undefined} aria-label={label} className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}>
              <Icon size={18} aria-hidden /><span>{label}</span>{to === '/compare' && selected.length > 0 && <small>{selected.length}</small>}
            </NavLink>
          ))}
        </div>)}
      </nav>
      <div className="sidebar-bottom"><Activity size={16} aria-hidden /><span>Local workspace</span></div>
    </aside>
    <div className="content-column">
      <header className="topbar">
        <div className="crumb">
          <button className="icon-button" aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} aria-controls="primary-nav"
            aria-expanded={!collapsed} onClick={() => {
              window.localStorage.setItem('scoutiq-sidebar', collapsed ? 'expanded' : 'collapsed'); setCollapsed(!collapsed)
            }}>{collapsed ? <PanelLeftOpen size={17} aria-hidden /> : <PanelLeftClose size={17} aria-hidden />}</button>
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
  return <Routes><Route element={<Layout />}>
    <Route index element={<Dashboard />} />
    <Route path="players" element={<Explorer />} />
    <Route path="players/:id" element={<ProfilePage />} />
    <Route path="compare" element={<ComparisonPage />} />
    <Route path="market" element={<Market />} />
    <Route path="shortlist" element={<Shortlist />} />
    <Route path="similarity" element={<Similarity />} />
    <Route path="recruitment" element={<Recruitment />} />
    {planned.map(({ to,label }) => <Route path={to} key={to} element={<Placeholder title={label} />} />)}
    <Route path="*" element={<><Status empty="Page not found." /><Link to="/" className="inline-link">Back to dashboard</Link></>} />
  </Route></Routes>
}

