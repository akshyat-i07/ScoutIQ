import { ArrowUpRight, Bookmark, Building2, ChartNoAxesCombined, Clock3, Database, Search, Trophy, Users } from 'lucide-react'
import { Link } from 'react-router-dom'
import { DatasetBadge, Heading, Status } from '../components/Ui'
import { useCatalogue, useShortlist } from '../state'
import { dateLabel, number } from '../format'

export function Dashboard() {
  const catalogue = useCatalogue()
  const shortlist = useShortlist()
  const rows = catalogue.data ?? []
  const counts = [
    { title: 'Players', value: catalogue.isSuccess ? new Set(rows.map((row) => row.player.id)).size : null, icon: Users, note: 'Unique players' },
    { title: 'Performance Profiles', value: catalogue.isSuccess ? rows.length : null, icon: Database, note: 'Club-season records',
      explanation: 'A player can have multiple performance profiles, including separate records for different clubs, seasons or providers.' },
    { title: 'Clubs', value: catalogue.isSuccess ? new Set(rows.map((row) => row.club_id)).size : null, icon: Building2, note: 'Represented in the dataset' },
    { title: 'Competitions', value: catalogue.isSuccess ? new Set(rows.map((row) => row.competition_id)).size : null, icon: Trophy, note: 'With performance records' },
    { title: 'Shortlisted', value: shortlist.data?.length ?? null, icon: Bookmark, note: 'Saved recruitment targets' },
  ]
  const tools = [
    { path: '/players', label: 'Player explorer', description: 'Search and filter club-season profiles.', icon: Search },
    { path: '/compare', label: 'Player comparison', description: 'Compare performance side by side.', icon: ChartNoAxesCombined },
    { path: '/market', label: 'Market intelligence', description: 'Find profiles within a valuation budget.', icon: Database },
  ]
  return <>
    <Heading title="Dashboard" description="Your football scouting workspace." action={rows.length > 0 && <DatasetBadge rows={rows} />} />
    {catalogue.isError && <Status error={catalogue.error} retry={() => catalogue.refetch()} />}
    <div className="summary-grid">
      {counts.map(({ title, value, icon: Icon, note, explanation }) => <section className="panel summary" key={title}>
        <div className="summary-label"><span>{title}</span>{explanation
          ? <span tabIndex={0} className="summary-help" aria-label={explanation}><Icon size={17} aria-hidden /><span className="summary-tooltip" role="tooltip">{explanation}</span></span>
          : <Icon size={17} aria-hidden />}</div>
        <strong>{catalogue.isPending && title !== 'Shortlisted' || shortlist.isPending && title === 'Shortlisted' ? '…' : number(value)}</strong>
        <small>{note}</small>
      </section>)}
    </div>
    <section className="dashboard-section">
      <h2>Scouting tools</h2>
      <div className="tool-grid">{tools.map(({ path, label, description, icon: Icon }) => <Link className="panel tool-card" to={path} key={path}>
        <span className="tool-icon"><Icon size={19} aria-hidden /></span><span><strong>{label}</strong><small>{description}</small></span><ArrowUpRight size={17} aria-hidden />
      </Link>)}</div>
    </section>
    <div className="dashboard-columns dashboard-section">
      <section className="panel">
        <div className="panel-heading"><h2>Recent shortlist additions</h2><Link className="inline-link" to="/shortlist">View shortlist <ArrowUpRight size={14} aria-hidden /></Link></div>
        {shortlist.isPending || shortlist.isError || !shortlist.data?.length ? <Status loading={shortlist.isPending} error={shortlist.error} empty="No players saved yet." retry={() => shortlist.refetch()} />
          : <div className="activity-list">{[...shortlist.data].sort((a,b) => b.added_at.localeCompare(a.added_at)).slice(0,5).map((item) =>
            <Link to={`/players/${item.player.id}`} key={item.player.id}><span><Bookmark size={15} aria-hidden />{item.player.display_name}</span><small><Clock3 size={13} aria-hidden />{dateLabel(item.added_at)}</small></Link>)}</div>}
      </section>
      <section className="panel dataset-panel">
        <div className="panel-heading"><h2>Data coverage</h2></div>
        {catalogue.isPending ? <Status loading /> : !rows.length ? <Status empty="No performance profiles available." /> : <dl>
          <dt>Seasons</dt><dd>{[...new Set(rows.map((row) => row.season))].join(', ')}</dd>
          <dt>Competitions</dt><dd>{[...new Set(rows.map((row) => row.competition))].sort().join(', ')}</dd>
          <dt>Performance providers</dt><dd>{[...new Set(rows.map((row) => row.provider))].join(', ')}</dd>
          <dt>Releases</dt><dd>{[...new Set(rows.map((row) => row.release))].join(', ')}</dd>
        </dl>}
      </section>
    </div>
  </>
}
