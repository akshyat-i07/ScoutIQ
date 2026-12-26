import { useQuery } from '@tanstack/react-query'
import { RotateCcw } from 'lucide-react'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import type { Performance, Sort } from '../api'
import { ProfileValuations } from './profileVisuals'
import { ClubPicker } from '../components/ClubPicker'
import { PlayerResultIdentity, PlayerResultsTable, ResultsPager, ResultsState, ResultsToolbar } from '../components/PlayerResults'
import { ScoutingDisclosure, ScoutingRange } from '../components/ScoutingFields'
import './intelligence.css'
import './profile.css'
import { PlayerSearch } from '../components/PlayerSearch'
import { CompareButton, Heading, SaveButton, Status } from '../components/Ui'
import { ageLabel, compactMoney, dateLabel, estimate, number, role, valuationSourceLabel } from '../format'
import { historyQuery, useDataset } from '../state'
import { useDebounced, validCutoff } from '../search'
import { ValuationAmount } from '../components/Valuation'
import { ageFilters, eurosFromMillions, numericFilters, positions, scoutFilters } from './explorerFilters'
import type { Draft } from './explorerFilters'

const presets = [[0,5],[5,10],[10,25],[25,50],[50,100]] as const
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
  const [pageSize, setPageSize] = useState(10)
  const provider = dataset.data?.valuation_provider
  const cutoff = date ?? dataset.data?.valuation_as_of ?? ''
  const source = provider ? valuationSourceLabel(provider) : 'Unavailable'
  const directory = dataset.data?.scouting_clubs ?? []
  const leagues = [...new Map(directory.map((club) => [club.competition_id, club.competition]))]
  const clubs = directory.filter((club) => !scouting.competition_id || String(club.competition_id) === scouting.competition_id)
  // A zero lower bound does not narrow eligible market estimates.
  const minimum = /^0+(?:\.0+)?$/.test(typed.minimum?.trim() ?? '') ? {} : eurosFromMillions(typed.minimum ?? '')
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
    setTyped({}); setScouting({}); setDate(undefined); setSort(defaultSort); setOffset(0); setPageSize(10)
  }

  function setScout(key: keyof Draft, value: string) {
    setScouting(previous => ({ ...previous, [key]: value, ...(key === 'competition_id' ? { club_id: '' } : {}) }))
    setOffset(0)
  }

  const sortField = sort.startsWith('value') ? 'value' : sort
  const chips = [
    ...amounts.flatMap(([key, label]) => typed[key] ? [{ label: label.split(' market')[0] + ' €' + typed[key] + 'M', remove: () => setText(key, '') }] : []),
    ...ageFilters.flatMap(([key, label]) => typed[key] ? [{ label: label + ' ' + typed[key], remove: () => setText(key, '') }] : []),
    ...(typed.min_minutes ? [{ label: typed.min_minutes + '+ minutes', remove: () => setText('min_minutes', '') }] : []),
    ...(scouting.position ? [{ label: role(scouting.position), remove: () => setScout('position', '') }] : []),
    ...(scouting.competition_id ? [{ label: leagues.find(([id]) => String(id) === scouting.competition_id)?.[1] ?? 'League', remove: () => setScout('competition_id', '') }] : []),
    ...(scouting.club_id ? [{ label: clubs.find(club => String(club.id) === scouting.club_id)?.name ?? 'Club', remove: () => setScout('club_id', '') }] : []),
    ...(date && date !== dataset.data?.valuation_as_of ? [{ label: 'As of ' + dateLabel(date), remove: () => { setDate(undefined); setOffset(0) } }] : []),
  ]
  return <div className="intelligence-workspace scouting-filters">
    <Heading title="Market Intelligence" description="Discover recruitment opportunities within your budget." />
    <section className="panel intelligence-panel">
      <div className="intelligence-heading"><h2>Set your recruitment budget</h2>
        <div className="row-actions"><span className="pill">{activeCount} active filters</span>
          <button className="button" onClick={reset}><RotateCcw size={15} aria-hidden /> Reset Filters</button></div>
      </div>
      <ScoutingRange label="Budget range (€M)" fields={amounts.map(([key, label]) => ({ label, value: typed[key] ?? '', inputMode: 'decimal',
        onChange: value => setText(key, value) }))} />
      <div className="scouting-presets" role="group" aria-label="Budget presets">
        {presets.map(([low, high]) => <button className="button" type="button" key={high}
          aria-pressed={typed.minimum === String(low) && typed.maximum === String(high)} onClick={() => {
            setTyped(previous => ({ ...previous, minimum: String(low), maximum: String(high) }))
            setOffset(0)
          }}>€{low}–{high}M</button>)}
      </div>
      <div className="filter-grid scouting-filter-grid scouting-primary-filters">
        <label>Position<select value={scouting.position ?? ''} onChange={event => setScout('position', event.target.value)}>
          <option value="">All positions</option>{positions.map(position => <option value={position} key={position}>{role(position)}</option>)}</select></label>
        <label>League<select value={scouting.competition_id ?? ''} onChange={event => setScout('competition_id', event.target.value)}>
          <option value="">All leagues</option>{leagues.map(([id, league]) => <option value={id} key={id}>{league}</option>)}</select></label>
      </div>
      <ScoutingDisclosure label="Advanced Filters">
        <ScoutingRange label="Age range (years)" fields={ageFilters.map(([key, label]) => ({ label, value: typed[key] ?? '', onChange: value => setText(key, value) }))} />
        <ClubPicker clubs={clubs.map(club => [club.id, club.name])} value={scouting.club_id ?? ''} onChange={value => setScout('club_id', value)} />
        {numericFilters.map(([key, label]) => <label key={key}>{label}<input inputMode="numeric" value={typed[key] ?? ''}
          onChange={event => setText(key, event.target.value)} /></label>)}
        <label>Valuation as of<input type="date" min="1800-01-01" value={cutoff}
          onChange={event => { setDate(event.target.value); setOffset(0) }} /></label>
      </ScoutingDisclosure>
      {chips.length > 0 && <div className="filter-chips" aria-label="Active filters">{chips.map(chip =>
        <button type="button" className="button" key={chip.label} onClick={chip.remove} aria-label={'Remove ' + chip.label}>{chip.label} ×</button>)}</div>}
      <ScoutingDisclosure label="About historical valuations" filters={false}>
        <p>Source {provider ? source : dataset.isPending ? 'loading…' : 'unavailable'}. Eligible observations are dated on or before the cutoff and within 180 days. Historical estimates do not represent transfer fees.</p>
      </ScoutingDisclosure>
    </section>
    <section className="panel intelligence-results">
      <ResultsToolbar title={ready && results.data ? number(total) + ' matching performance profiles' : 'Market opportunities'}>
        <label className="inline-field">Sort attribute<select value={sortField} onChange={event => {
          const value = event.target.value
          setSort(value === 'value' ? 'value_desc' : value as Sort); setOffset(0)
        }}><option value="value">Market valuation</option><option value="age">Age</option><option value="minutes">Minutes played</option><option value="name">Player name</option></select></label>
        <label className="inline-field">Sort order<select disabled={sortField !== 'value'} value={sort} onChange={event => { setSort(event.target.value as Sort); setOffset(0) }}>
          {sortField === 'value' ? <><option value="value_desc">Highest first</option><option value="value_asc">Lowest first</option></>
            : <option value={sort}>{sort === 'age' ? 'Lowest first' : sort === 'minutes' ? 'Highest first' : 'A–Z'}</option>}
        </select></label>
      </ResultsToolbar>
      {dataset.isError ? <ResultsState error={dataset.error} retry={() => dataset.refetch()} />
        : error ? <p className="filter-guidance inline-error" role="alert">{error}</p>
        : waiting || dataset.isPending || (ready && results.isPending) ? <ResultsState loading />
        : !ready ? <ResultsState empty="Enter a market value or select scouting criteria to find eligible profiles." />
        : results.isError ? <ResultsState error={results.error} retry={() => results.refetch()} />
        : !total ? <ResultsState empty="No profiles have an eligible estimate for these filters." />
        : <>
          <p className="data-note">Estimates as of {dateLabel(cutoff)}</p>
          <PlayerResultsTable label="Budget matches" columns={['Player','Season','Age','Nationality','Position','League','Minutes','Goals','Assists','xG','Market valuation','Actions']}
            numeric={[2,6,7,8,9,10]}>
            {results.data?.results.map(row => <tr key={row.profile_id}>
              <PlayerResultIdentity row={row} /><td>{row.season}</td><td className="numeric">{ageLabel(row, true)}</td>
              <td>{row.player.nationality ?? '—'}</td><td>{role(row.position)}</td><td>{row.competition}</td>
              {[row.minutes, row.goals, row.assists, row.expected_goals].map((value, index) => <td className="numeric" key={index}>{number(value)}</td>)}
              <td className="numeric">{row.eligible_valuation ? <button type="button" className="text-button" onClick={() => setSelected(row)}
                aria-label={'Inspect valuation history for ' + row.player.display_name}><ValuationAmount item={row.eligible_valuation} />
                <small className="cell-note">{dateLabel(row.eligible_valuation.observed_on)}</small></button> : '—'}</td>
              <td><div className="row-actions"><SaveButton playerId={row.player.id} compact confirmPulse /><CompareButton row={row} compact /></div></td>
            </tr>)}
          </PlayerResultsTable>
          <ResultsPager offset={offset} size={pageSize} count={results.data?.results.length ?? 0} total={total}
            maxOffset={100_000} onPage={setOffset} onSize={size => { setPageSize(size); setOffset(0) }} />
        </>}
    </section>
    <section className="panel intelligence-panel">
      <div className="intelligence-heading"><h2>Inspect Valuation History</h2>{selected && <div className="row-actions">
        <Link className="button" to={'/players/' + selected.player.id + '?profile=' + selected.profile_id} state={{ profileOrigin: '/market' }}>View Profile</Link>
        <button className="button" type="button" onClick={() => setSelected(undefined)}>Clear player</button>
      </div>}</div>
      <PlayerSearch label={selected ? 'Find a replacement player' : 'Find a player to inspect'} onSelect={setSelected} />
      {selected && <div className="intelligence-reveal" key={selected.player.id}>
        <h3>{selected.player.display_name}</h3><p className="data-note">{selected.club} · {selected.competition} · {selected.season}</p>
        {snapshot && <p className="data-note">At {dateLabel(cutoff)} · {source} · {snapshot.status}{snapshot.item && <> · <ValuationAmount item={snapshot.item} /> · observed {dateLabel(snapshot.item.observed_on)}</>}</p>}
        {history.isPending || history.isError ? <Status loading={history.isPending} error={history.error} retry={() => history.refetch()} />
          : <ProfileValuations observations={observations} />}
      </div>}
    </section>
  </div>
}
