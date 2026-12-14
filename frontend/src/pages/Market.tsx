import { useQuery } from '@tanstack/react-query'
import { RotateCcw } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import type { Performance, Sort } from '../api'
import { HistoryChart } from '../components/HistoryChart'
import { PlayerSearch } from '../components/PlayerSearch'
import { CompareButton, Heading, PlayerName, SaveButton, Status } from '../components/Ui'
import { ageLabel, compactMoney, dateLabel, estimate, number, role, valuationSourceLabel } from '../format'
import { historyQuery, useDataset } from '../state'
import { useDebounced, validCutoff } from '../search'
import { ValuationAmount } from '../components/Valuation'
import { ageFilters, eurosFromMillions, numericFilters, positions, scoutFilters } from './explorerFilters'
import type { Draft } from './explorerFilters'

const pageSize = 10
const defaultSort: Sort = 'value_desc'
const amounts = [['minimum', 'Minimum market value (€M)'], ['maximum', 'Maximum market value (€M)']] as const
type TypedFilters = { minimum?: string; maximum?: string; min_age?: string; max_age?: string; min_minutes?: string }

export function Market() {
  const dataset = useDataset()
  const [typed, setTyped] = useState<TypedFilters>({})
  const settled = useDebounced(typed, 300)
  const [scouting, setScouting] = useState<Draft>({})
  const [date, setDate] = useState<string>()
  const [sort, setSort] = useState<Sort>(defaultSort)
  const [selected, setSelected] = useState<Performance>()
  const [offset, setOffset] = useState(0)
  const provider = dataset.data?.valuation_provider
  const cutoff = date ?? dataset.data?.valuation_as_of ?? ''
  const source = provider ? valuationSourceLabel(provider) : 'Unavailable'
  const directory = dataset.data?.scouting_clubs ?? []
  const leagues = [...new Map(directory.map((club) => [club.competition_id, club.competition]))]
  const clubs = directory.filter((club) => !scouting.competition_id || String(club.competition_id) === scouting.competition_id)
  const minimum = eurosFromMillions(typed.minimum ?? '')
  const maximum = eurosFromMillions(typed.maximum ?? '')
  const checked = scoutFilters({ ...scouting, min_age: typed.min_age, max_age: typed.max_age, min_minutes: typed.min_minutes }, cutoff)
  const bounds = { min_value_eur: minimum.euros, max_value_eur: maximum.euros }
  const activeCount = Object.keys(checked.filters ?? {}).length + Number(minimum.euros !== undefined)
    + Number(maximum.euros !== undefined) + Number(Boolean(date && date !== dataset.data?.valuation_as_of))
  const error = minimum.error || maximum.error || checked.error
    || (minimum.euros !== undefined && maximum.euros !== undefined && minimum.euros > maximum.euros
      ? 'Minimum market value must not exceed maximum market value.' : '')
    || (activeCount && !dataset.isPending && !provider ? 'The valuation source is unavailable. Check the backend dataset configuration.' : '')
    || (activeCount && !dataset.isPending && !validCutoff(cutoff) ? 'Enter a valid valuation date.' : '')
  const waiting = Boolean(activeCount) && typed !== settled
  const ready = activeCount > 0 && !waiting && !error && Boolean(provider) && validCutoff(cutoff)
  const params = { ...checked.filters, ...bounds, valuation_provider: provider ?? undefined, valuation_as_of: cutoff, sort, offset, limit: pageSize }
  const results = useQuery({
    queryKey: ['market', ready ? params : null], enabled: ready, queryFn: ({ signal }) => api.search(params, signal),
  })
  const history = useQuery({ ...historyQuery(selected?.player.id ?? 0), enabled: Boolean(selected) })
  const observations = (history.data?.observations ?? []).filter((item) => item.provider === provider)
  const snapshot = history.isSuccess && provider && validCutoff(cutoff) ? estimate(observations, provider, cutoff) : null
  const total = results.data?.total ?? 0

  function setText(key: keyof TypedFilters, value: string) {
    setTyped((previous) => ({ ...previous, [key]: value }))
    setOffset(0)
  }
  function reset() {
    setTyped({}); setScouting({}); setDate(undefined); setSort(defaultSort); setOffset(0)
  }

  return <>
    <Heading title="Market intelligence" description="Discover players using dated market estimates. These estimates are not transfer fees." />
    <section className="panel">
      <div className="panel-heading"><h2>Budget discovery</h2>
        <div className="row-actions"><span className="pill">{activeCount} active filters</span>
          <button className="button" onClick={reset}><RotateCcw size={15} aria-hidden /> Reset filters</button></div>
      </div>
      <div className="budget-form">
        <div className="filter-grid">
          {amounts.map(([key, label]) => <label key={key}>{label}<input inputMode="decimal" placeholder="e.g. 2.5"
            value={typed[key] ?? ''} onChange={(event) => setText(key, event.target.value)} /></label>)}
          {ageFilters.map(([key, label]) => <label key={key}>{label}<input inputMode="numeric" value={typed[key] ?? ''}
            onChange={(event) => setText(key, event.target.value)} /></label>)}
          <label>Position<select value={scouting.position ?? ''} onChange={(event) => {
            setScouting({ ...scouting, position: event.target.value }); setOffset(0)
          }}><option value="">All positions</option>{positions.map((position) => <option value={position} key={position}>{role(position)}</option>)}</select></label>
          <label>League<select value={scouting.competition_id ?? ''} onChange={(event) => {
            setScouting({ ...scouting, competition_id: event.target.value, club_id: '' }); setOffset(0)
          }}><option value="">All leagues</option>{leagues.map(([id, league]) => <option value={id} key={id}>{league}</option>)}</select></label>
          <label>Club<select value={scouting.club_id ?? ''} onChange={(event) => {
            setScouting({ ...scouting, club_id: event.target.value }); setOffset(0)
          }}><option value="">All clubs</option>{clubs.map((club) => <option value={club.id} key={club.id}>{club.name}</option>)}</select></label>
          {numericFilters.map(([key, label]) => <label key={key}>{label}<input inputMode="numeric" value={typed[key] ?? ''}
            onChange={(event) => setText(key, event.target.value)} /></label>)}
          <label>Valuation as of<input type="date" min="1800-01-01" value={cutoff}
            onChange={(event) => { setDate(event.target.value); setOffset(0) }} /></label>
          <label>Sort<select value={sort} onChange={(event) => { setSort(event.target.value as Sort); setOffset(0) }}>
            <option value="value_desc">Market value: high to low</option><option value="value_asc">Market value: low to high</option>
            <option value="age">Age: youngest first</option><option value="minutes">Minutes played</option><option value="name">Player name</option>
          </select></label>
        </div>
        <p className="data-note">Source {provider ? source : dataset.isPending ? 'loading…' : 'unavailable'}. Estimates must be observed on or before the selected date and within 180 days.</p>
      </div>
      {dataset.isError ? <Status error={dataset.error} retry={() => dataset.refetch()} />
        : error ? <p className="filter-guidance inline-error" role="alert">{error}</p>
        : waiting || dataset.isPending || (ready && results.isPending) ? <Status loading />
        : !ready ? <Status empty="Enter a market value or select scouting criteria to find eligible profiles." />
        : results.isError ? <Status error={results.error} retry={() => results.refetch()} />
        : <>
          <div className="panel-heading" role="status">
            <strong>{number(total)} matching profiles</strong>
            <span className="muted">{[
              minimum.euros !== undefined ? `from ${compactMoney(minimum.euros)}` : '',
              maximum.euros !== undefined ? `up to ${compactMoney(maximum.euros)}` : '',
              `as of ${dateLabel(cutoff)}`,
            ].filter(Boolean).join(' · ')}</span>
          </div>
          {!total ? <Status empty="No profiles have an eligible estimate for these filters." />
            : <><div className="table-scroll" tabIndex={0} role="region" aria-label="Budget matches"><table>
              <thead><tr>{['Player name','Club','League','Age','Position','Minutes played','Estimated market value','Valuation date','Actions']
                .map((label) => <th scope="col" key={label}>{label}</th>)}</tr></thead>
              <tbody>{results.data?.results.map((row) => {
                const value = row.eligible_valuation
                return <tr key={row.profile_id}><td><PlayerName row={row} /></td><td>{row.club}</td><td>{row.competition}</td>
                  <td>{ageLabel(row, true)}</td><td>{role(row.position)}</td><td>{number(row.minutes)}</td>
                  <td>{value ? <button className="text-button" onClick={() => setSelected(row)}
                    aria-label={`Inspect valuation history for ${row.player.display_name}`}><ValuationAmount item={value} /></button> : '—'}</td>
                  <td>{value ? dateLabel(value.observed_on) : '—'}</td>
                  <td><div className="row-actions"><SaveButton playerId={row.player.id} compact /><CompareButton row={row} compact /></div></td></tr>
              })}</tbody>
            </table></div>
            <div className="pager"><span>{offset + 1}–{Math.min(offset + pageSize, total)} of {number(total)}</span><div>
              <button className="button" disabled={offset === 0} onClick={() => setOffset(offset - pageSize)}>Previous</button>
              <button className="button" disabled={offset + pageSize >= total || offset + pageSize > 100_000}
                onClick={() => setOffset(offset + pageSize)}>Next</button>
            </div></div></>}
        </>}
    </section>
    <section className="panel dashboard-section">
      <div className="panel-heading"><h2>Inspect valuation history</h2>{selected && <Link className="inline-link" to={`/players/${selected.player.id}?profile=${selected.profile_id}`}>Player profile</Link>}</div>
      <div className="budget-form"><PlayerSearch label="Find a player to inspect" onSelect={setSelected} />
        {selected && <div className="history-selection"><strong>{selected.player.display_name} · {selected.club} · {selected.season}</strong>
          {snapshot && <p className="data-note">At {dateLabel(cutoff)} · {source} · {snapshot.status}{snapshot.item && <> · <ValuationAmount item={snapshot.item} /> · observed {dateLabel(snapshot.item.observed_on)}</>}</p>}</div>}
      </div>
      {selected && (history.isPending || history.isError ? <Status loading={history.isPending} error={history.error} retry={() => history.refetch()} /> :
        <HistoryChart key={selected.player.id} observations={observations} />)}
    </section>
  </>
}
