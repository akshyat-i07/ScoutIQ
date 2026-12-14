import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import type { ShortlistItem } from '../api'
import { CompareButton, Heading, SaveButton, Status } from '../components/Ui'
import { dateLabel } from '../format'
import { profileQuery, useShortlist } from '../state'

function SavedPlayer({ item }: { item: ShortlistItem }) {
  const profile = useQuery(profileQuery(item.player.id))
  return <tr>
    <td><Link className="player-link" to={`/players/${item.player.id}`}>{item.player.display_name}</Link></td>
    <td>{profile.isPending ? 'Loading…' : profile.isError ? <button className="text-button" onClick={() => profile.refetch()}>Retry profiles</button>
      : profile.data?.performances.length ? profile.data.performances.map((row) => <div className="shortlist-stint" key={row.profile_id}>
          <Link className="inline-link" to={`/players/${item.player.id}?profile=${row.profile_id}`}>{row.club} · {row.season}</Link>
          <CompareButton row={row} compact />
        </div>) : 'Unavailable'}</td>
    <td>{item.player.nationality ?? '—'}</td>
    <td>{dateLabel(item.added_at)}</td>
    <td><SaveButton playerId={item.player.id} compact /></td>
  </tr>
}

export function Shortlist() {
  const query = useShortlist()
  return <>
    <Heading title="Shortlist" description="Review and manage your saved recruitment targets." action={<Link to="/players" className="button">Find players</Link>} />
    <section className="panel">
      <div className="panel-heading"><h2>Saved players{query.data ? ` (${query.data.length})` : ''}</h2></div>
      {query.isPending || query.isError || !query.data?.length ? <Status loading={query.isPending} error={query.error} empty="No players saved yet." retry={() => query.refetch()} />
        : <div className="table-scroll" tabIndex={0} role="region" aria-label="Saved players"><table><thead><tr>
          <th scope="col">Player</th><th scope="col">Club-season profiles</th><th scope="col">Nationality</th><th scope="col">Saved</th><th scope="col">Remove</th>
        </tr></thead><tbody>{query.data.map((item) => <SavedPlayer key={item.player.id} item={item} />)}</tbody></table></div>}
    </section>
  </>
}
