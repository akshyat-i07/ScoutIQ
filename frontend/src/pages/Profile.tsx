import { useQuery } from '@tanstack/react-query'
import { ArrowLeft } from 'lucide-react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { HistoryChart } from '../components/HistoryChart'
import { CompareButton, DatasetBadge, Heading, SaveButton, Status } from '../components/Ui'
import { ageLabel, number, role } from '../format'
import { historyQuery, profileQuery } from '../state'
import { api } from '../api'

function StartingPositions({ profileId, season, competition }: { profileId: number; season: string; competition: string }) {
  const query = useQuery({ queryKey: ['similarity-role', 'lineup-positions', profileId],
    queryFn: () => api.similarityRole(profileId) })
  const evidence = query.data?.position_evidence
  return <section className="panel dashboard-section">
    <div className="panel-heading"><h2>Recorded starting positions</h2><small>{competition} · {season}</small></div>
    {!query.data ? <Status loading={query.isPending} error={query.error} retry={() => query.refetch()} />
      : evidence?.total_starts ? <>
        <p className="data-note">{evidence.total_starts} starts · {evidence.primary_position ? `Primary ${evidence.primary_position}` : 'Insufficient evidence for a primary position'}</p>
        <ul>{evidence.distribution.map((entry) => <li key={entry.position}>
          <span>{entry.position} · {entry.starts} starts · {(entry.share * 100).toFixed(1)}%</span>
          {entry.position !== evidence.primary_position && <small className="cell-note">{entry.established ? 'Established secondary position' : 'Limited experience'}</small>}
          <progress aria-label={entry.position} max={1} value={entry.share} />
        </li>)}</ul>
        <p className="data-note">{evidence.source}. Shares measure starts. Performance statistics cover the whole club-season.</p>
      </> : <p className="data-note">Recorded starting positions are unavailable. {query.data.basis === 'inferred' && `Statistical analysis suggests ${query.data.label}.`}</p>}
  </section>
}

export function ProfilePage() {
  const { id } = useParams()
  const playerId = Number(id)
  const [params, setParams] = useSearchParams()
  const validId = Number.isInteger(playerId) && playerId > 0 && playerId <= 2147483647
  const profile = useQuery({ ...profileQuery(playerId), enabled: validId })
  const history = useQuery({ ...historyQuery(playerId), enabled: Boolean(profile.data) })
  if (!validId) return <Status empty="Player not found." />
  if (!profile.data) return <Status loading={profile.isPending} error={profile.error} retry={() => profile.refetch()} />
  const { player, performances } = profile.data
  const selected = performances.find((row) => row.profile_id === Number(params.get('profile')))
  const row = selected ?? performances[0]
  const observations = row ? profile.data.profile_metrics[row.profile_id] ?? [] : []
  return <>
    <Link className="inline-link back-link" to="/players"><ArrowLeft size={16} aria-hidden /> Player explorer</Link>
    <Heading title={player.display_name}
      description={row ? `${row.club} · ${row.competition} · ${row.season}` : 'Player profile'}
      action={<div className="form-actions"><SaveButton playerId={playerId} />{row && <CompareButton row={row} />}</div>} />
    {row ? <>
      {params.has('profile') && !selected && <p className="data-note" role="status">That performance profile is unavailable. Showing another profile for this player.</p>}
      <section className="panel profile-metadata">
        <label>Season and club profile<select aria-label="Season and club profile" value={row.profile_id} onChange={(event) => setParams({ profile: event.target.value })}>
          {performances.map((item) => <option key={item.profile_id} value={item.profile_id}>{item.season} · {item.club} · {item.competition} · {item.provider}</option>)}
        </select></label>
        <div><small>Position</small><strong>{role(row.position)}</strong></div>
        <div><small>Nationality</small><strong>{player.nationality ?? 'Unavailable'}</strong></div>
        <div><small>Birth year</small><strong>{player.birth_year ?? 'Unavailable'}</strong></div>
        <div><small>Age at season end</small><strong>{ageLabel(row)}</strong></div>
        <DatasetBadge rows={[row]} />
      </section>
      <StartingPositions profileId={row.profile_id} season={row.season} competition={row.competition} />
      <section className="panel dashboard-section">
        <div className="panel-heading"><h2>Performance</h2><small>{row.provider} · {row.release}</small></div>
        <table><thead><tr><th scope="col">Metric</th><th scope="col">Total</th><th scope="col">Per 90</th></tr></thead><tbody>
          {([['Minutes', row.minutes, null], ['Goals', row.goals, row.goals_per90], ['Assists', row.assists, row.assists_per90], ['Expected goals', row.expected_goals, row.expected_goals_per90]] as const)
            .map(([label,total,rate]) => <tr key={label}><th scope="row">{label}</th><td>{number(total)}</td><td>{number(rate)}</td></tr>)}
        </tbody></table>
      </section>
      {observations.length > 0 && <section className="panel dashboard-section">
        <div className="panel-heading"><h2>Scouting statistics</h2></div>
        <div className="table-scroll" tabIndex={0} role="region" aria-label="Scouting statistics">
          <table><thead><tr><th scope="col">Metric</th><th scope="col">Value</th><th scope="col">Unit</th><th scope="col">Total</th></tr></thead>
            <tbody>{observations.map((item) => <tr key={item.id}><th scope="row" title={item.description}>{item.name}</th>
              <td>{number(item.value)}</td><td>{item.unit}</td><td>{number(item.total)}</td></tr>)}</tbody>
          </table>
        </div>
      </section>}
    </> : <Status empty="No performance profiles are available for this player." />}
    <section className="panel dashboard-section">
      <div className="panel-heading"><h2>Valuation history</h2><small>Market estimates in EUR</small></div>
      {history.isPending || history.isError ? <Status loading={history.isPending} error={history.error} retry={() => history.refetch()} />
        : <HistoryChart key={playerId} observations={history.data?.observations ?? []} />}
    </section>
  </>
}
