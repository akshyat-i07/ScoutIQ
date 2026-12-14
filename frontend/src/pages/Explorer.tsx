import { keepPreviousData, useQuery, useQueryClient } from '@tanstack/react-query'
import { ChevronLeft, ChevronRight, RotateCcw, Search, SlidersHorizontal, X } from 'lucide-react'
import { useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../api'
import type { Performance, Sort } from '../api'
import { CompareButton, DatasetBadge, Heading, PlayerName, SaveButton, Status } from '../components/Ui'
import { ageLabel, number, role } from '../format'
import { useDebounced } from '../search'
import { EligibleEstimate, LatestValue } from '../components/Valuation'
import { ageFilters, directoryFilters, numericFilters, positions, scoutFilters } from './explorerFilters'
import type { Draft, FilterKey } from './explorerFilters'
import { useDataset } from '../state'

const roleCode: Record<string, string> = { goalkeeper: 'GK', defender: 'DF', midfielder: 'MF', forward: 'FW', unknown: 'N/A' }

export function Explorer() {
  const client = useQueryClient()
  const searchInput = useRef<HTMLInputElement>(null)
  const [draft, setDraft] = useState<Draft>({})
  const [typed, setTyped] = useState<Draft>({})
  const delayed = useDebounced(typed, 300)
  const [q, setQ] = useState('')
  const term = useDebounced(q.trim())
  const [offset, setOffset] = useState(0)
  const [limit, setLimit] = useState(10)
  const [sort, setSort] = useState<Sort>('name')
  const [advanced, setAdvanced] = useState(false)
  const [observed, setObserved] = useState<Performance[]>([])
  const dataset = useDataset(advanced || Boolean(draft.valuation_millions))
  const cutoff = draft.valuation_as_of ?? dataset.data?.valuation_as_of ?? ''
  const provider = dataset.data?.valuation_provider
  const checked = scoutFilters(draft, cutoff, provider)
  const hasCriteria = Boolean(q.trim() || Object.keys(checked.filters ?? {}).length)
  const waiting = Boolean(q.trim() && term !== q.trim()) || Object.entries(typed)
    .some(([key, value]) => value.trim() && delayed[key as FilterKey] !== value)
  const ready = hasCriteria && !checked.error && !waiting
  const params = { ...checked.filters, q: q.trim() || undefined, sort, limit, offset }
  const result = useQuery({
    queryKey: ['explorer', ready ? params : null], enabled: ready,
    queryFn: ({ signal }) => api.search(params, signal), placeholderData: keepPreviousData,
  })
  const rows = result.data?.results ?? []
  useEffect(() => {
    if (!ready || !result.data || result.isPlaceholderData) return
    const matches = result.data.results
    setObserved((previous) => {
      const known = new Set(previous.map((row) => row.profile_id))
      const additions = matches.filter((row) => !known.has(row.profile_id))
      return additions.length ? [...previous, ...additions].slice(-300) : previous
    })
  }, [ready, result.data, result.isPlaceholderData])
  const cached = client.getQueryData<Performance[]>(['catalogue'])
  const directory = useMemo(() => directoryFilters.map(([id, field]) =>
    new Map([...(cached ?? []), ...observed].map((row) =>
      [row[id], field === 'season' ? `${row.season} · ${row.competition}` : row[field]]))),
  [cached, observed])
  function setField(key: FilterKey, value: string, instant = false) {
    setDraft((previous) => ({ ...previous, [key]: value }))
    setTyped((previous) => ({ ...previous, [key]: instant ? '' : value }))
    setOffset(0)
  }
  const reset = () => { setDraft({}); setTyped({}); setOffset(0) }
  const updateQuery = (value: string) => { setQ(value); setOffset(0) }
  const budgetActive = Boolean(draft.valuation_millions?.trim())
  const chips = [
    ...directoryFilters.map(([key, , label], index) => ({
      key, label, value: draft[key] && (directory[index].get(Number(draft[key])) ?? draft[key]),
      clear: () => setField(key, '', true),
    })),
    { key: 'position', label: 'Position', value: draft.position && role(draft.position), clear: () => setField('position', '') },
    { key: 'nationality', label: 'Nationality', value: draft.nationality, clear: () => setField('nationality', '') },
    ...[...numericFilters, ...ageFilters].map(([key, label]) => ({
      key, label, value: key === 'min_minutes' && /^0+$/.test(draft[key]?.trim() ?? '') ? '' : draft[key], clear: () => setField(key, ''),
    })),
    { key: 'budget', label: 'Budget', value: budgetActive ? (checked.budget ? 'Set' : 'Incomplete or invalid') : '', clear: () => {
      setField('valuation_millions', '')
      setOffset(0)
    } },
  ].filter((chip) => chip.value?.trim())
  const pending = hasCriteria && (waiting || result.isFetching)
  const showRows = !checked.error && hasCriteria && rows.length > 0
    && !(budgetActive && (!ready || result.isPlaceholderData))
  const currentPage = ready && !result.isPlaceholderData && result.data

  return <>
    <Heading title="Player explorer" description="Search by name or narrow results by club, season or performance."
      action={showRows && <DatasetBadge rows={rows} />} />
    <section className="panel explorer">
      <div className="table-toolbar">
        <div className="search-form"><div className="search-input explorer-search">
          <Search size={17} aria-hidden />
          <input ref={searchInput} type="search" aria-label="Search by player name" placeholder="Search by player name" maxLength={100}
            value={q} onChange={(event) => updateQuery(event.target.value)}
            onKeyDown={(event) => { if (event.key === 'Escape') updateQuery('') }} />
          {q && <button className="clear-search" title="Clear search" aria-label="Clear search" onClick={() => {
            updateQuery(''); searchInput.current?.focus()
          }}><X size={16} aria-hidden /></button>}
        </div></div>
        <button className="button" aria-expanded={advanced} aria-controls={advanced ? 'explorer-filters' : undefined} onClick={() => setAdvanced(!advanced)}>
          <SlidersHorizontal size={16} aria-hidden /> Filters{chips.length > 0 && <span className="filter-count">{chips.length}</span>}
        </button>
        <label className="sort-label">Sort <select value={sort} onChange={(event) => { setSort(event.target.value as Sort); setOffset(0) }}>
          <option value="name">Name A–Z</option><option value="minutes">Most minutes</option><option value="goals">Most goals</option>
        </select></label>
      </div>
      {advanced && <div id="explorer-filters" className="filter-panel">
        <div className="filter-grid">
          {directoryFilters.map(([key, , label], index) => {
            const choices = directory[index]
            const value = draft[key] ?? ''
            return <label key={key}>{label}<select value={value} onChange={(event) => setField(key, event.target.value, true)}>
              <option value="">All</option>
              {value && !choices.has(Number(value)) && <option value={value}>ID {value}</option>}
              {[...choices].sort((a, b) => a[1].localeCompare(b[1])).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
            </select></label>
          })}
          <label>Position<select value={draft.position ?? ''} onChange={(event) => setField('position', event.target.value, true)}>
            <option value="">All</option>{positions.map((item) => <option key={item} value={item}>{role(item)}</option>)}
          </select></label>
          <label>Nationality<input value={draft.nationality ?? ''} maxLength={80} placeholder="e.g. ESP" onChange={(event) => setField('nationality', event.target.value)} /></label>
          {numericFilters.map(([key, label]) => <label key={key}>{label}<input inputMode="numeric" maxLength={16}
            value={draft[key] ?? ''} onChange={(event) => setField(key, event.target.value)} /></label>)}
          <label>Maximum market value (€M)<input inputMode="decimal" placeholder="e.g. 2.5" value={draft.valuation_millions ?? ''} onChange={(event) => setField('valuation_millions', event.target.value)} /></label>
          <label>Valuation as of<input type="date" min="1800-01-01" value={cutoff} onChange={(event) => setField('valuation_as_of', event.target.value, true)} /></label>
        </div>
        <fieldset className="age-filters"><legend>Age</legend><div className="filter-grid">
          {ageFilters.map(([key, label]) => <label key={key}>{label}<input inputMode="numeric" maxLength={3}
            value={draft[key] ?? ''} onChange={(event) => setField(key, event.target.value)} /></label>)}
        </div><p className="data-note">Approximate age at the end of each profile’s season.</p></fieldset>
        <p className="data-note">Valuation source {provider ?? (dataset.isPending ? 'loading…' : 'unavailable')}.</p>
        <details className="directory-fallback"><summary>Enter club, competition or season ID</summary>
          <p className="data-note">Named choices come from profiles already loaded. Use a known ID or start with another criterion to discover choices.</p>
          <div className="filter-grid">{directoryFilters.map(([key, , label]) => <label key={key}>{label} ID<input inputMode="numeric" maxLength={10} value={draft[key] ?? ''}
            onChange={(event) => setField(key, event.target.value)} /></label>)}</div>
        </details>
        <div className="form-actions"><button className="button" type="button" onClick={reset}><RotateCcw size={15} aria-hidden /> Reset filters</button></div>
      </div>}
      {!!chips.length && <div className="filter-chips" aria-label="Active filters">{chips.map((chip) =>
        <button className="button" key={chip.key} aria-label={`Remove ${chip.label.toLowerCase()} filter`} onClick={chip.clear}>{chip.label}: {chip.value}<X size={13} aria-hidden /></button>
      )}</div>}
      {checked.error ? <p className="filter-guidance inline-error" role="alert">{checked.error} Results are paused until the filters are valid.</p>
        : !hasCriteria ? <div className="status discovery-empty"><Search size={24} aria-hidden /><h2>Find your next signing</h2>
          <p>Search for a player or select scouting criteria to discover matching profiles.</p></div>
        : result.isError ? <Status error={result.error} retry={() => result.refetch()} />
        : <>
          {pending && <p className="explorer-progress" role="status">{showRows ? 'Updating results… Previous matches shown.' : 'Finding matching profiles…'}</p>}
          {showRows && <div className="table-scroll explorer-results" tabIndex={0} role="region" aria-label="Player results" aria-busy={pending}>
            <table><thead><tr>
              {['Player / club','Season','Age','Nation','Position','Minutes','Goals','Assists','xG', checked.budget ? 'Estimate at cutoff' : 'Latest known estimate','Actions'].map((label, index) =>
                <th key={label} scope="col" className={index >= 5 && index <= 9 ? 'numeric' : undefined}>{label}</th>)}
            </tr></thead><tbody>{rows.map((row) => <tr key={row.profile_id}>
              <td><PlayerName row={row} /><small className="cell-note">{row.club}</small></td><td>{row.season}</td>
              <td><span title={row.player.birth_year === null ? 'Birth year unavailable' : 'Approximate age at season end'}
                aria-label={row.player.birth_year === null ? 'Birth year unavailable' : undefined}>{ageLabel(row, true)}</span></td>
              <td>{row.player.nationality ?? '—'}</td><td><abbr title={role(row.position)} aria-label={role(row.position)}>{roleCode[row.position] ?? role(row.position)}</abbr></td>
              {[row.minutes, row.goals, row.assists, row.expected_goals].map((value, index) => <td className="numeric" key={index}>{number(value)}</td>)}
              <td className="numeric">{checked.budget ? <EligibleEstimate item={row.eligible_valuation} />
                : <LatestValue playerId={row.player.id} />}</td>
              <td><div className="row-actions"><SaveButton playerId={row.player.id} compact /><CompareButton row={row} compact /></div></td>
            </tr>)}</tbody></table></div>}
          {!pending && !showRows && <Status empty="No profiles match your criteria." />}
        </>}
      {showRows && !result.isError && <div className="pager"><span>{currentPage ? `${offset + 1}–${offset + rows.length} of ${currentPage.total} profiles` : 'Updating profile count…'}</span><div>
        <label className="inline-field">Rows per page <select value={limit} onChange={(event) => { setLimit(Number(event.target.value)); setOffset(0) }}>
          {[5,10,20,50].map((size) => <option key={size} value={size}>{size}</option>)}
        </select></label>
        <button className="icon-button" aria-label="Previous page" disabled={!currentPage || offset === 0 || pending} onClick={() => setOffset(offset - limit)}><ChevronLeft size={17} aria-hidden /></button>
        <button className="icon-button" aria-label="Next page" disabled={!currentPage || offset + limit >= currentPage.total || offset + limit > 100_000 || pending}
          onClick={() => setOffset(offset + limit)}><ChevronRight size={17} aria-hidden /></button>
      </div></div>}
    </section>
    <p className="data-note">Ages are approximate. A dash indicates unavailable statistics. Profile counts include separate club-season stints. Market estimates are not transfer fees.</p>
  </>
}

