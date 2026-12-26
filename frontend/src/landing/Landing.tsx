import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { ArrowDown, ArrowRight, ArrowUpRight, ArrowLeftRight, CircleDollarSign, Menu, Radar, Search, Sparkles, Target, X } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'
import { Brand } from './Brand'
import { LandingData } from './LandingData'
import { scrollToLandingSection } from './landingScroll'
import '@fontsource-variable/inter'
import '@fontsource-variable/space-grotesk'
import './landing.css'

const Stadium = lazy(() => import('./Stadium'))

const features = [
  { to: '/players', title: 'Player Explorer', icon: Search, description: 'Discover talent and investigate club-season performance in depth.' },
  { to: '/compare', title: 'Player Comparison', icon: ArrowLeftRight, description: 'Compare profiles side by side and see where their performances differ.' },
  { to: '/similarity', title: 'Player Similarity', icon: Radar, description: 'Find players with a similar statistical playing profile.' },
  { to: '/market', title: 'Market Intelligence', icon: CircleDollarSign, description: 'Explore historical valuations and find options within your budget.' },
  { to: '/recruitment', title: 'Recruitment Intelligence', icon: Target, description: 'Rank candidates against tactical requirements and statistical priorities.' },
  { to: '/assistant', title: 'AI Recruitment Assistant', icon: Sparkles, description: 'Describe the profile you want and find candidates from the dataset.' },
]

export function Landing() {
  const { hash, key } = useLocation()
  const [menuOpen, setMenuOpen] = useState(false)
  const previousKey = useRef(key)
  useEffect(() => {
    const animate = previousKey.current !== key
    previousKey.current = key
    return scrollToLandingSection(hash, animate)
  }, [hash, key])

  useEffect(() => {
    const observer = new IntersectionObserver(entries => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue
        entry.target.classList.add('landing-revealed')
        observer.unobserve(entry.target)
      }
    }, { threshold: 0.12 })
    document.querySelectorAll('.landing-feature').forEach(card => observer.observe(card))
    return () => observer.disconnect()
  }, [])

  return <div className="landing-page">
    <a className="skip-link" href="#landing-main">Skip to content</a>
    <div className="landing-atmosphere" aria-hidden="true">
      <div className="landing-static-pitch"><i /><b /><span /><em /></div>
      <Suspense fallback={null}><Stadium /></Suspense>
    </div>
    <header className="landing-header">
      <nav className="landing-nav" aria-label="Landing navigation">
        <Link to="/" className="landing-home" onClick={() => setMenuOpen(false)}><Brand /></Link>
        <div className="landing-nav-links">
          <Link to="/" aria-current={!hash ? 'page' : undefined}>Home</Link>
          <Link to="/#features" aria-current={hash === '#features' ? 'location' : undefined}>Features</Link>
        </div>
        <Link className="landing-nav-dashboard" to="/dashboard">Dashboard <ArrowUpRight size={15} aria-hidden /></Link>
        <button type="button" className="landing-menu-toggle" aria-label={menuOpen ? 'Close navigation' : 'Open navigation'}
          aria-controls="landing-mobile-nav" aria-expanded={menuOpen} onClick={() => setMenuOpen(!menuOpen)}
          onKeyDown={event => { if (event.key === 'Escape') setMenuOpen(false) }}>
          {menuOpen ? <X size={21} /> : <Menu size={21} />}
        </button>
        {menuOpen && <div className="landing-mobile-nav" id="landing-mobile-nav" onKeyDown={event => {
          if (event.key === 'Escape') {
            setMenuOpen(false)
            document.querySelector<HTMLButtonElement>('.landing-menu-toggle')?.focus()
          }
        }}>
          <Link to="/" onClick={() => setMenuOpen(false)}>Home</Link>
          <Link to="/#features" onClick={() => setMenuOpen(false)}>Features</Link>
          <Link to="/dashboard" onClick={() => setMenuOpen(false)}>Dashboard <ArrowUpRight size={15} aria-hidden /></Link>
        </div>}
      </nav>
    </header>
    <main id="landing-main">
      <section className="landing-hero" aria-labelledby="landing-title">
        <div className="landing-hero-copy">
          <Brand hero />
          <p className="landing-kicker">Football <span>·</span> Data <span>·</span> Intelligence</p>
          <h1 id="landing-title">See the game <span>differently.</span></h1>
          <p className="landing-intro">Discover talent, understand player performance and make smarter recruitment decisions with football analytics and AI-powered scouting.</p>
          <Link className="landing-primary" to="/#features">Explore Features <ArrowDown size={17} aria-hidden /></Link>
        </div>
      </section>
      <section className="landing-section landing-features" id="features" aria-labelledby="features-title">
        <div className="landing-section-heading">
          <p className="landing-kicker">The ScoutIQ toolkit</p>
          <h2 id="features-title">Every tool. <span>One platform.</span></h2>
          <p>From player discovery to intelligent recruitment.</p>
        </div>
        <div className="landing-feature-grid">
          {features.map(({ to, title, icon: Icon, description }, index) => <Link className="landing-feature" key={to} to={to}
            style={{ animationDelay: `${(index % 3) * 65}ms` }}>
            <div className="landing-feature-top"><span className="landing-feature-icon"><Icon size={22} strokeWidth={1.65} aria-hidden /></span><ArrowUpRight size={19} aria-hidden /></div>
            <h3>{title}</h3><p>{description}</p>
          </Link>)}
        </div>
      </section>
      <LandingData />
      <section className="landing-section landing-final" id="discovery" aria-labelledby="discovery-title">
        <div className="landing-cta">
          <Brand compact />
          <h2 id="discovery-title">Your next discovery starts here.</h2>
          <p>Explore the data. Discover the talent. Make smarter scouting decisions.</p>
          <Link className="landing-primary" to="/dashboard">Open ScoutIQ Dashboard <ArrowRight size={17} aria-hidden /></Link>
        </div>
      </section>
    </main>
    <footer className="landing-footer">
      <Link to="/"><Brand /></Link>
      <span>Historical football performance and valuations</span>
      <div><Link to="/#features">Features</Link><Link to="/dashboard">Dashboard</Link></div>
    </footer>
  </div>
}
