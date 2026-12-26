import { useEffect, useMemo, useState } from 'react'
import { ArrowRight, ArrowUpRight, Bookmark, Building2, CalendarDays, Database, Trophy, Users } from 'lucide-react'
import { Link } from 'react-router-dom'
import { Status } from '../components/Ui'
import { useCatalogue, useShortlist } from '../state'
import type { Performance } from '../api'

const formatter = new Intl.NumberFormat()
const revealedCounts = new Set<string>()

function Count({ id, value }: { id: string; value: number }) {
  const [shown, setShown] = useState(() => revealedCounts.has(id) ||
    window.matchMedia('(prefers-reduced-motion: reduce)').matches ? value : 0)
  useEffect(() => {
    if (revealedCounts.has(id)) return
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      revealedCounts.add(id)
      return
    }
    const start = performance.now()
    let frame = 0
    function tick(now: number) {
      const progress = Math.min(1, (now - start) / 420)
      setShown(Math.round(value * (1 - (1 - progress) ** 3)))
      if (progress < 1) frame = requestAnimationFrame(tick)
      else revealedCounts.add(id)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [id, value])
  return <><span aria-hidden="true">{formatter.format(revealedCounts.has(id) ? value : shown)}</span>
    <span className="sr-only">{formatter.format(value)}</span></>
}

function summarize(rows: Performance[]) {
  const players = new Set<number>()
  const clubs = new Set<number>()
  const seasons = new Set<string>()
  const providers = new Set<string>()
  const releases = new Set<string>()
  const leagues = new Map<number, { name: string; count: number }>()
  for (const row of rows) {
    players.add(row.player.id)
    clubs.add(row.club_id)
    seasons.add(row.season)
    providers.add(row.provider)
    releases.add(row.release)
    const league = leagues.get(row.competition_id)
    if (league) league.count++
    else leagues.set(row.competition_id, { name: row.competition, count: 1 })
  }
  return {
    players: players.size, clubs: clubs.size, seasons: [...seasons].sort().join(', '),
    providers: [...providers].sort().join(', '), releases: [...releases].sort().join(', '),
    leagues: [...leagues.values()].sort((a, b) => b.count - a.count || a.name.localeCompare(b.name)),
  }
}

function TacticalPitch() {
  return <svg className="dashboard-pitch" viewBox="0 0 500 260" fill="none" aria-hidden="true">
    <g transform="translate(58 19) skewX(-13)" stroke="currentColor" strokeWidth="1.4">
      <rect x="0" y="0" width="390" height="222" rx="10" />
      <path d="M195 0v222M0 53h61v116H0m390-116h-61v116h61M0 82h23v58H0m390-58h-23v58h23" />
      <circle cx="195" cy="111" r="35" />
      <path d="m55 148 72-59 69 46 55-65 77 33" strokeDasharray="5 7" strokeWidth="2.5" />
      {[[55,148],[127,89],[196,135],[251,70],[328,103]].map(([x,y]) =>
        <circle key={x} cx={x} cy={y} r="6" fill="currentColor" strokeWidth="0" />)}
    </g>
  </svg>
}

export function Dashboard() {
  const catalogue = useCatalogue()
  const shortlist = useShortlist()
  const summary = useMemo(() => summarize(catalogue.data ?? []), [catalogue.data])
  const total = catalogue.data?.length
  const cards = [
    { label: 'Unique Players', icon: Users, value: catalogue.data && summary.players, pending: catalogue.isPending },
    { label: 'Performance Profiles', icon: Database, value: total, pending: catalogue.isPending, detail: 'Club-season records. A player can have more than one profile.' },
    { label: 'Football Clubs', icon: Building2, value: catalogue.data && summary.clubs, pending: catalogue.isPending },
    { label: 'Competitions', icon: Trophy, value: catalogue.data && summary.leagues.length, pending: catalogue.isPending },
    { label: 'Shortlisted', icon: Bookmark, value: shortlist.data?.length, pending: shortlist.isPending },
    { label: 'Dataset Season', icon: CalendarDays, value: summary.seasons || undefined, pending: catalogue.isPending },
  ]
  const chartMax = Math.max(1, Math.ceil((summary.leagues[0]?.count ?? 0) / 100) * 100)

  return <div className="dashboard-overview">
    <section className="dashboard-welcome" aria-labelledby="dashboard-title">
      <TacticalPitch />
      <div><p className="dashboard-eyebrow">Scouting workspace</p>
        <h1 id="dashboard-title">Football intelligence.</h1>
        <p>Discover your next recruitment target.</p>
        <Link className="button primary dashboard-start" to="/players">Start Scouting <ArrowRight size={16} aria-hidden /></Link>
      </div>
    </section>
    <section className="dashboard-stat-grid" aria-label="Dataset statistics">
      {cards.map(({ label, icon: Icon, value, pending, detail }) => {
        const content = <>
          <span className="dashboard-stat-icon"><Icon size={18} aria-hidden /></span>
          <strong aria-busy={pending} className={typeof value === 'string' ? 'dashboard-stat-season' : undefined}>
            {pending ? <span className="dashboard-skeleton" aria-label="Loading" /> : typeof value === 'number'
              ? <Count id={label} value={value} /> : value ?? '—'}
          </strong>
          <span className="dashboard-stat-label" title={detail}>{label}</span>
        </>
        return label === 'Shortlisted'
          ? <Link className="panel dashboard-stat dashboard-stat-link" key={label} to="/shortlist">{content}
            <ArrowUpRight className="dashboard-stat-arrow" size={16} aria-hidden /></Link>
          : <div className="panel dashboard-stat" title={detail} key={label}>{content}</div>
      })}
    </section>
    {shortlist.isError && <div className="dashboard-fetch-error" role="alert">Shortlist count unavailable.
      <button className="button" onClick={() => shortlist.refetch()}>Retry shortlist</button></div>}
    <section className="panel dashboard-coverage" aria-labelledby="dashboard-coverage-title">
      <header className="dashboard-panel-heading"><span className="dashboard-panel-icon"><Trophy size={20} aria-hidden /></span>
        <div><h2 id="dashboard-coverage-title">Competition Coverage</h2>
          <p>Performance profiles by league{summary.seasons ? ` · ${summary.seasons}` : ''}</p></div>
      </header>
      {catalogue.isError ? <Status error={catalogue.error} retry={() => catalogue.refetch()} /> :
        catalogue.isPending ? <div className="coverage-list" role="status" aria-label="Loading competition coverage">
          {Array.from({ length: 5 }, (_, index) => <span key={index} className="dashboard-skeleton coverage-skeleton" />)}
        </div> : !summary.leagues.length ? <Status empty="No performance profiles are available." /> :
        <div className="coverage-chart">
          <ul className="coverage-list" aria-label="Performance profiles by competition">
            {summary.leagues.map(({ name, count }) => <li key={name} className="coverage-row" title={`${name}: ${formatter.format(count)} performance profiles`}>
              <span>{name}</span><span className="coverage-track" aria-hidden="true">
                <i style={{ width: `${count / chartMax * 100}%` }} /></span><strong>{formatter.format(count)}</strong>
            </li>)}
          </ul>
          <div className="coverage-axis" aria-hidden="true"><span>0</span><span>{formatter.format(chartMax / 2)}</span><span>{formatter.format(chartMax)}</span></div>
        </div>}
    </section>
    <section className="panel dashboard-dataset" aria-labelledby="dashboard-data-title">
      <header className="dashboard-panel-heading"><span className="dashboard-panel-icon"><Database size={20} aria-hidden /></span>
        <div><h2 id="dashboard-data-title">Dataset Information</h2><p>Historical scouting data</p></div>
      </header>
      <dl className="dashboard-metadata">
        {[
          ['Season coverage', summary.seasons], ['Competitions', summary.leagues.map(league => league.name).join(', ')],
          ['Performance provider', summary.providers], ['Dataset release', summary.releases],
        ].map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{catalogue.isPending
          ? <span className="dashboard-skeleton" aria-label="Loading" /> : value || '—'}</dd></div>)}
        <div><dt>Dataset status</dt><dd><span className="dashboard-historical">Historical snapshot</span></dd></div>
      </dl>
    </section>
  </div>
}
