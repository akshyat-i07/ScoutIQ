import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Info, RotateCcw, Search, SlidersHorizontal, X } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../api'
import type { Performance, Sort } from '../api'
import { ClubPicker } from '../components/ClubPicker'
import { ScoutingRange, ScoutingSummary } from '../components/ScoutingFields'
import { CompareButton, Heading, SaveButton, Status } from '../components/Ui'
import { PlayerResultIdentity, PlayerResultsTable, ResultsPager, ResultsState, ResultsToolbar } from '../components/PlayerResults'
import { ageLabel, number, role, valuationSourceLabel } from '../format'
import { useDebounced } from '../search'
import { EligibleEstimate, LatestValue } from '../components/Valuation'
import { ageFilters, eurosFromMillions, positions, scoutFilters } from './explorerFilters'
import type { Draft, FilterKey } from './explorerFilters'
import { useDataset } from '../state'
import './explorer.css'

const roleCode: Record<string, string> = { goalkeeper: 'GK', defender: 'DF', midfielder: 'MF', forward: 'FW', unknown: 'N/A' }
const sortOptions = { name: ['Player name', 'A–Z'], minutes: ['Minutes played', 'Highest first'],
  goals: ['Goals', 'Highest first'], age: ['Age', 'Lowest first'] } as const
type ExplorerSort = keyof typeof sortOptions | 'value_asc' | 'value_desc'
const isValuationSort = (sort: ExplorerSort) => sort === 'value_asc' || sort === 'value_desc'
const key = 'scoutiq:explorer:v1'
interface Session { q: string; draft: Draft; offset: number; limit: number; sort: ExplorerSort; advanced: boolean }
const defaults: Session = { q: '', draft: {}, offset: 0, limit: 10, sort: 'name', advanced: false }
function restore(): Session {
  try { return { ...defaults, ...JSON.parse(sessionStorage.getItem(key) ?? '{}') } }
  catch { return defaults }
}
const headings = ['Player / club','Season','Age','Nation','Position','Minutes','Goals','Assists','xG']

export function Explorer() {
  const client = useQueryClient()
  const searchInput = useRef<HTMLInputElement>(null)
  const [session, setSession] = useState(restore)
  const { q, draft, offset, limit, sort, advanced } = session
  const [observed, setObserved] = useState<Performance[]>([])
  const alwaysInstant = useRef<Set<FilterKey>>(new Set())
  const delayed = useDebounced(draft, 300)
  const term = useDebounced(q.trim())
  const dataset = useDataset()
  const cutoff = draft.valuation_as_of ?? dataset.data?.valuation_as_of ?? ''
  const provider = dataset.data?.valuation_provider
  const checked = scoutFilters(draft, cutoff, provider)
  const budgetActive = Boolean(draft.valuation_millions?.trim())
  const hasCriteria = Boolean(q.trim() || Object.keys(checked.filters ?? {}).length ||
    Object.entries(draft).some(([field, value]) => field !== 'valuation_as_of' && value.trim() && (field !== 'min_minutes' || Number(value) !== 0)))
  const waiting = term !== q.trim() || Object.entries(draft).some(([field, value]) =>
    !alwaysInstant.current.has(field as FilterKey) && (value ?? '') !== (delayed[field as FilterKey] ?? ''))
  const waitingForSource = budgetActive && dataset.isPending
  const ready = hasCriteria && !checked.error && !waiting && !waitingForSource
  const effectiveSort = isValuationSort(sort) && !checked.budget ? 'name' : sort
  const params = { ...checked.filters, q: q.trim() || undefined, sort: effectiveSort as Sort, limit, offset }
  const result = useQuery({
    queryKey: ['explorer', ready ? params : null], enabled: ready,
    queryFn: ({ signal }) => api.search(params, signal),
  })
  const rows = result.data?.results ?? []
  useEffect(() => {
    try { sessionStorage.setItem(key, JSON.stringify(session)) } catch { /* storage may be disabled */ }
  }, [session])
  useEffect(() => {
    if (!ready || !result.data) return
    setObserved(previous => {
      const known = new Set(previous.map(row => row.profile_id))
      const additions = result.data.results.filter(row => !known.has(row.profile_id))
      return additions.length ? [...previous, ...additions].slice(-300) : previous
    })
  }, [ready, result.data])
  const cached = client.getQueryData<Performance[]>(['catalogue'])
  const metadataClubs = dataset.data?.scouting_clubs
  const directory = useMemo(() => {
    const source = [...(cached ?? []), ...observed]
    const clubs = metadataClubs ?? source.map(row => ({ id: row.club_id, name: row.club,
      competition_id: row.competition_id, competition: row.competition }))
    const seasons = new Map(source.map(row => [row.season_id, {
      name: `${row.season} · ${row.competition}`, competition: row.competition_id,
    }]))
    return { clubs, seasons, competitions: new Map(clubs.map(row => [row.competition_id, row.competition])) }
  }, [cached, observed, metadataClubs])
  const selectedSeason = directory.seasons.get(Number(draft.season_id))
  const scope = Number(draft.competition_id) || selectedSeason?.competition
  const clubs = [...new Map(directory.clubs.filter(row => !scope || row.competition_id === scope)
    .map(row => [row.id, row.name]))].sort((a, b) => a[1].localeCompare(b[1]))
  const [notice, setNotice] = useState('')

  function update(patch: Partial<Session>) {
    setSession(previous => ({ ...previous, ...patch }))
  }
  function edit(fields: Draft, instant = false) {
    for (const field of Object.keys(fields) as FilterKey[]) {
      if (instant) alwaysInstant.current.add(field)
      else alwaysInstant.current.delete(field)
    }
    setNotice('')
    setSession(previous => {
      const next = { ...previous.draft, ...fields }
      const keepSort = !isValuationSort(previous.sort) || Boolean(next.valuation_millions?.trim())
      return { ...previous, draft: next, sort: keepSort ? previous.sort : 'name', offset: 0 }
    })
  }
  function selectCompetition(value: string) {
    const club = Number(draft.club_id)
    const isIncompatible = Boolean(value && club && directory.clubs.some(row => row.id === club)
      && !directory.clubs.some(row => row.id === club && row.competition_id === Number(value)))
    const seasonConflict = Boolean(value && selectedSeason && selectedSeason.competition !== Number(value))
    edit({ competition_id: value, ...(isIncompatible ? { club_id: '' } : {}),
      ...(seasonConflict ? { season_id: '' } : {}) }, true)
    if (isIncompatible || seasonConflict) setNotice('The previous club or season selection was cleared because it belongs to another competition.')
  }
  function selectSeason(value: string) {
    const competition = directory.seasons.get(Number(value))?.competition
    if (!competition) { edit({ season_id: value }, true); return }
    const club = Number(draft.club_id)
    const conflict = club && directory.clubs.some(row => row.id === club)
      && !directory.clubs.some(row => row.id === club && row.competition_id === competition)
    edit({ season_id: value,
      ...(draft.competition_id && Number(draft.competition_id) !== competition ? { competition_id: '' } : {}),
      ...(conflict ? { club_id: '' } : {}) }, true)
    if (conflict) setNotice('The previous club selection was cleared because it belongs to another competition.')
  }
  const reset = () => { setNotice(''); update({ draft: {}, offset: 0, sort: isValuationSort(sort) ? 'name' : sort }) }
  const updateQuery = (value: string) => update({ q: value, offset: 0 })
  const chip = (label: string, field: FilterKey, value?: string) => ({ label, value, clear: () => edit({ [field]: '' }, true) })
  const ages = [draft.min_age?.trim(), draft.max_age?.trim()]
  const budget = eurosFromMillions(draft.valuation_millions ?? '')
  const chips = [
    chip('Competition', 'competition_id', draft.competition_id && (directory.competitions.get(Number(draft.competition_id)) ?? draft.competition_id)),
    chip('Club', 'club_id', draft.club_id && (directory.clubs.find(club => club.id === Number(draft.club_id))?.name ?? draft.club_id)),
    chip('Season', 'season_id', draft.season_id && (selectedSeason?.name ?? draft.season_id)),
    chip('Position', 'position', draft.position && role(draft.position)),
    chip('Nationality', 'nationality', draft.nationality?.trim()),
    { label: 'Age', value: ages[0] && ages[1] ? `${ages[0]}–${ages[1]}` : ages[0] ? `${ages[0]}+` : ages[1] ? `Up to ${ages[1]}` : '',
      clear: () => edit({ min_age: '', max_age: '' }, true) },
    chip('Minimum minutes', 'min_minutes', Number(draft.min_minutes) !== 0 ? draft.min_minutes?.trim() : ''),
    chip('Maximum value', 'valuation_millions', budgetActive ? (budget.euros !== undefined ? `€${draft.valuation_millions}M` : 'Invalid amount') : ''),
    chip('Valuation date', 'valuation_as_of', budgetActive && draft.valuation_as_of !== dataset.data?.valuation_as_of ? draft.valuation_as_of : ''),
  ].filter(item => item.value)
  const pending = hasCriteria && (waiting || waitingForSource || result.isFetching)
  const showRows = ready && rows.length > 0
  const valuationOrder = isValuationSort(effectiveSort)
  const sortAttribute = valuationOrder ? 'valuation' : effectiveSort
  const fixedOrder = sortOptions[sortAttribute as keyof typeof sortOptions]?.[1] ?? 'Lowest first'
  const coverage = dataset.data && [
    cached ? `${number(new Set(cached.map(row => row.player.id)).size)} players` : '',
    `${number(new Set(directory.clubs.map(club => club.id)).size)} clubs`,
    `${number(directory.competitions.size)} competitions`,
  ].filter(Boolean).join(' · ')
  const columns = [...headings, checked.budget ? 'Estimate at cutoff' : 'Latest known estimate', 'Actions']

  return <div className="explore">
    <Heading title="Player Explorer" description="Discover your next signing." />
    <section className="panel explore-panel">
      <div className={`explore-search-area${hasCriteria ? ' explore-search-compact' : ''}`}>
        <div className="explore-intro" inert={hasCriteria} aria-hidden={hasCriteria}>
          <div><div className="explore-intro-content"><span className="explore-search-symbol"><Search size={24} aria-hidden /></span>
            <h2>Who are you scouting?</h2>
            <p>Search for a player or narrow your discovery using scouting criteria.</p></div></div>
        </div>
        <div className="explore-toolbar">
          <div className="search-input explorer-search">
            <Search size={18} aria-hidden /><input ref={searchInput} type="search" aria-label="Search by player name"
              placeholder="Search by player name" maxLength={100} value={q} onChange={event => updateQuery(event.target.value)}
              onKeyDown={event => { if (event.key === 'Escape') updateQuery('') }} />
            {q && <button type="button" className="clear-search" aria-label="Clear search" onClick={() => {
              updateQuery(''); searchInput.current?.focus()
            }}><X size={16} aria-hidden /></button>}
          </div>
          <button className="button primary explore-filter-button" aria-expanded={advanced} aria-controls="explorer-filters"
            onClick={() => update({ advanced: !advanced })}><SlidersHorizontal size={16} aria-hidden /> Filters
            {chips.length > 0 && <span>{chips.length}</span>}</button>
        </div>
        <div className="explore-shortcuts" inert={hasCriteria} aria-hidden={hasCriteria}>
          <div><div className="row-actions" aria-label="Position shortcuts">
            {positions.filter(position => position !== 'unknown').map(position => <button key={position} className="button"
              onClick={() => edit({ position }, true)}>{role(position)}</button>)}
          </div><p className="data-note">{coverage ? `Historical dataset · ${coverage}` :
            dataset.isError ? 'Historical coverage unavailable.' : 'Loading historical coverage…'}</p></div>
        </div>
      </div>
      <div id="explorer-filters" className={`explore-filter-collapse${advanced ? ' explore-filter-open' : ''}`}
        inert={!advanced} aria-hidden={!advanced}>
        <div><div className="explore-filters scouting-filters">
          <div className="explore-filter-groups">
            <fieldset><legend>Player identity</legend>
              <label>Position<select value={draft.position ?? ''} onChange={event => edit({ position: event.target.value }, true)}>
                <option value="">All positions</option>{positions.map(item => <option key={item} value={item}>{role(item)}</option>)}
              </select></label>
              <label>Nationality code<input value={draft.nationality ?? ''} maxLength={80} placeholder="e.g. ESP"
                onChange={event => edit({ nationality: event.target.value })} /></label>
              <ScoutingRange label="Age range (years)" fields={ageFilters.map(([field, label]) => ({
                label, maxLength: 3, value: draft[field] ?? '', onChange: value => edit({ [field]: value }),
              }))} />
            </fieldset>
            <fieldset><legend>Competition and performance</legend>
              <label>Competition<select value={draft.competition_id ?? ''} onChange={event => selectCompetition(event.target.value)}>
                <option value="">All competitions</option>
                {[...directory.competitions].sort((a, b) => a[1].localeCompare(b[1])).map(([id, name]) =>
                  <option key={id} value={id}>{name}</option>)}
              </select></label>
              <ClubPicker clubs={clubs} value={draft.club_id ?? ''} onChange={id => edit({ club_id: id }, true)} />
              <div className="explore-filter-pair">
                <label>Season<select value={draft.season_id ?? ''} onChange={event => selectSeason(event.target.value)}>
                  <option value="">All seasons</option>
                  {draft.season_id && !selectedSeason && <option value={draft.season_id}>Season ID {draft.season_id}</option>}
                  {[...directory.seasons].filter(([, season]) => !draft.competition_id || season.competition === Number(draft.competition_id))
                    .map(([id, season]) => <option key={id} value={id}>{season.name}</option>)}
                </select></label>
                <label>Minimum minutes<input inputMode="numeric" value={draft.min_minutes ?? ''} maxLength={10}
                  onChange={event => edit({ min_minutes: event.target.value })} /></label>
              </div>
              <details className="directory-fallback"><ScoutingSummary>Enter a known ID</ScoutingSummary>
                <div className="explore-filter-pair">
                  {(['club_id', 'competition_id', 'season_id'] as const).map((field, index) => <label key={field}>
                    {['Club ID', 'Competition ID', 'Season ID'][index]}<input inputMode="numeric" maxLength={10}
                      value={draft[field] ?? ''} onChange={event => field === 'competition_id' ? selectCompetition(event.target.value)
                        : field === 'season_id' ? selectSeason(event.target.value) : edit({ [field]: event.target.value })} />
                  </label>)}
                </div>
              </details>
            </fieldset>
            <fieldset><legend>Market valuation</legend>
              <div className="explore-filter-pair">
                <label>Maximum value (€M)<input inputMode="decimal" placeholder="e.g. 2.5" value={draft.valuation_millions ?? ''}
                  onChange={event => edit({ valuation_millions: event.target.value })} /></label>
                <label>Valuation as of<input type="date" min="1800-01-01" value={cutoff}
                  onChange={event => edit({ valuation_as_of: event.target.value }, true)} /></label>
              </div>
              {provider && <small>Source: {valuationSourceLabel(provider)}</small>}
            </fieldset>
          </div>
          <div className="explore-filter-footer"><small>Results update automatically.</small><div className="row-actions">
            <button className="button" onClick={reset}><RotateCcw size={14} aria-hidden /> Clear All</button>
            <button className="button" onClick={() => update({ advanced: false })}>Hide Filters</button>
          </div></div>
        </div></div>
      </div>
      {chips.length > 0 && <div className="filter-chips explore-chips" aria-label="Active filters">
        {chips.map(item => <button className="button" key={item.label} aria-label={`Remove ${item.label.toLowerCase()} filter`}
          onClick={item.clear}>{item.label}: {item.value}<X size={13} aria-hidden /></button>)}
        <button className="text-button" onClick={reset}>Clear All</button>
      </div>}
      {notice && <p className="filter-guidance" role="status">{notice}</p>}
      {hasCriteria && <div className="explore-results">
        <ResultsToolbar title={ready && result.data ? `${number(result.data.total)} matching performance profiles` : 'Matching profiles'}>
            <label className="inline-field">Sort attribute<select value={sortAttribute} onChange={event => {
              const value = event.target.value
              update({ sort: value === 'valuation' ? 'value_asc' : value as keyof typeof sortOptions, offset: 0 })
            }}>
              {Object.entries(sortOptions).map(([value, [label]]) => <option key={value} value={value}>{label}</option>)}
              {checked.budget && <option value="valuation">Estimate at cutoff</option>}
            </select></label>
            <label className="inline-field">Sort order{valuationOrder
              ? <select value={effectiveSort} onChange={event => update({ sort: event.target.value as ExplorerSort, offset: 0 })}>
                  <option value="value_asc">Lowest first</option><option value="value_desc">Highest first</option>
                </select>
              : <select value={fixedOrder} disabled title="The API provides one order for this attribute."><option>{fixedOrder}</option></select>}
            </label>
        </ResultsToolbar>
        {waitingForSource ? <Status loading /> : checked.error
          ? <p className="filter-guidance inline-error" role="alert">{checked.error} Results are paused until the filters are valid.</p>
          : result.isError ? <Status error={result.error} retry={() => result.refetch()} />
          : !showRows && pending ? <ResultsState loading /> : !showRows ? <ResultsState empty="No profiles match your criteria. Try widening or removing a filter." /> :
          <PlayerResultsTable columns={columns} numeric={[2,5,6,7,8,9]} label="Player results" busy={pending}>
            {rows.map(row => <tr key={row.profile_id}>
              <PlayerResultIdentity row={row} /><td>{row.season}</td>
              <td className="numeric"><span title={row.player.birth_year === null ? 'Birth year unavailable' : 'Approximate age at season end'}
                aria-label={row.player.birth_year === null ? 'Birth year unavailable' : undefined}>{ageLabel(row, true)}</span></td>
              <td>{row.player.nationality ?? '—'}</td><td><abbr title={role(row.position)} aria-label={role(row.position)}>{roleCode[row.position] ?? role(row.position)}</abbr></td>
              {[row.minutes, row.goals, row.assists, row.expected_goals].map((value, index) => <td className="numeric" key={index}>{number(value)}</td>)}
              <td className="numeric">{checked.budget ? <EligibleEstimate item={row.eligible_valuation} />
                : <LatestValue playerId={row.player.id} />}</td>
              <td><div className="row-actions"><SaveButton playerId={row.player.id} compact confirmPulse /><CompareButton row={row} compact /></div></td>
            </tr>)}
          </PlayerResultsTable>}
        {showRows && result.data && !result.isError && <ResultsPager offset={offset} size={limit} count={rows.length}
          total={result.data.total} busy={pending} maxOffset={100_000}
          onPage={next => update({ offset: next })} onSize={size => update({ limit: size, offset: 0 })} />}
      </div>}
    </section>
    <details className="explore-data-note"><ScoutingSummary><Info size={15} aria-hidden /> Understanding these figures</ScoutingSummary>
      <p>Ages are approximate and measured at the end of the profile’s season. A dash indicates unavailable statistics. Profile counts include separate club-season stints. Performance figures are historical. The latest known estimate shown without a budget filter may differ from the estimate eligible at a historical cutoff. Market estimates are not transfer fees.</p>
    </details>
  </div>
}

