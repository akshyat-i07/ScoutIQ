import { useEffect, useRef, useState } from 'react'
import { ArrowUpRight, ChartNoAxesCombined } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useCatalogue, compatible } from '../state'
import { number, profileLink } from '../format'

export function LandingData() {
  const analytics = useRef<HTMLElement>(null)
  const [near, setNear] = useState(false)
  const catalogue = useCatalogue(near)
  useEffect(() => {
    const element = analytics.current
    if (!element) return
    const observer = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) return
      setNear(true)
      observer.disconnect()
    }, { rootMargin: '400px' })
    observer.observe(element)
    return () => observer.disconnect()
  }, [])
  const rows = catalogue.data ?? []
  const first = rows.reduce<(typeof rows)[number] | undefined>(
    (best, row) => !best || row.minutes > best.minutes ? row : best, undefined)
  const second = first && rows.reduce<(typeof rows)[number] | undefined>((best, row) =>
    row.player.id !== first.player.id && compatible(row, first) && row.competition_id === first.competition_id &&
    row.position === first.position && (!best || row.minutes > best.minutes) ? row : best, undefined)
  const counts = [
    ['Unique players', new Set(rows.map(row => row.player.id)).size],
    ['Performance profiles', rows.length],
    ['Football clubs', new Set(rows.map(row => row.club_id)).size],
    ['Competitions', new Set(rows.map(row => row.competition_id)).size],
  ] as const
  const seasons = [...new Set(rows.map(row => row.season))].sort()

  return <>
    <section className="landing-section landing-analytics" id="analytics" ref={analytics} aria-labelledby="analytics-title">
      <div className="landing-analytics-copy">
        <p className="landing-kicker">Performance intelligence</p>
        <h2 id="analytics-title">Go beyond <span>the obvious.</span></h2>
        <p>Put performance in context. Compare what players deliver over a season and follow the numbers into a deeper scouting analysis.</p>
        <Link className="landing-inline" to="/compare">Explore Player Comparison <ArrowUpRight size={16} aria-hidden /></Link>
        <small className="landing-tactical-note">Stadium markers and passing paths are illustrative.</small>
      </div>
      <div className="landing-preview">
        <header><ChartNoAxesCombined size={20} aria-hidden /><h3>Performance snapshot</h3></header>
        {first && second ? <>
          <p>{first.competition} · {first.season} · Historical profiles</p>
          <dl>{[first, second].map(row => <div key={row.profile_id}>
            <dt><Link to={profileLink(row)}>{row.player.display_name}</Link><small>{row.club}</small></dt>
            <dd><strong>{number(row.goals_per90)}</strong><small>Goals / 90</small></dd>
            <dd><strong>{number(row.minutes)}</strong><small>Minutes</small></dd>
          </div>)}</dl>
        </> : <>
          <div className="landing-tactical-preview" aria-hidden="true"><i /><i /><i /><i /><i /></div>
          <p>Illustrative tactical view · {catalogue.isError ? 'Historical profiles unavailable' : 'Player analysis uses historical records'}</p>
        </>}
      </div>
    </section>
    <section className="landing-section landing-coverage" aria-labelledby="coverage-title">
      <div className="landing-section-heading">
        <p className="landing-kicker">Dataset coverage</p>
        <h2 id="coverage-title">The data behind the tools.</h2>
        <p>{seasons.length ? `Historical season coverage · ${seasons.join(', ')}` :
          catalogue.isError ? 'Historical dataset unavailable. Start the local backend to load coverage.' :
          catalogue.isSuccess ? 'No historical profiles are available.' : 'Historical dataset coverage'}</p>
      </div>
      <dl aria-busy={near && catalogue.isPending}>{counts.map(([label, value]) => <div key={label}>
        <dt>{label}</dt><dd>{catalogue.isSuccess ? number(value) : '—'}</dd>
      </div>)}</dl>
    </section>
  </>
}
