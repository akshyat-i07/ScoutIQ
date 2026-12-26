import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useLayoutEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import type { RecruitmentRecommendation, RecruitmentRequest, RecruitmentResult } from '../api'
import { RecruitmentConversation } from '../components/RecruitmentConversation'
import { Heading, SaveButton, Status } from '../components/Ui'
import { PlayerResultIdentity, PlayerResultsTable, ResultsPager, ResultsSearch, ResultsState, ResultsToolbar } from '../components/PlayerResults'
import { ScoutingChoiceCard, ScoutingDisclosure, ScoutingLeagues, ScoutingRange, ScoutingSummary } from '../components/ScoutingFields'
import { ClubPicker } from '../components/ClubPicker'
import './intelligence.css'
import { RecruitmentAnalysis } from '../components/RecruitmentAnalysis'
import { EligibleEstimate } from '../components/Valuation'
import { ageLabel, compactMoney, dateLabel, number, role, valuationSourceLabel } from '../format'
import { useDebounced, validCutoff } from '../search'
import { useDataset } from '../state'
import { ageFilters, eurosFromMillions, scoutFilters } from './explorerFilters'
import type { Draft } from './explorerFilters'

const storageKey = 'scoutiq:recruitment:v1'
const priorities = ['Off', 'Low', 'Medium', 'High', 'Essential']
const sortFields = {
  score: { label: 'Recruitment score', asc: 'score_asc', desc: 'score' },
  name: { label: 'Player name', asc: 'name', desc: 'name_desc' },
  age: { label: 'Age', asc: 'age_asc', desc: 'age_desc' },
  value: { label: 'Market valuation', asc: 'value_asc', desc: 'value_desc' },
  minutes: { label: 'Minutes played', asc: 'minutes_asc', desc: 'minutes' },
} as const
type Sort = NonNullable<RecruitmentRequest['sort']>
interface Session {
  position: string
  season?: string
  leagueIds?: number[]
  draft: Draft
  minimum: string
  maximum: string
  minutes: string
  limit: string
  priorities: Record<string, number>
  submitted?: RecruitmentRequest
  sort: Sort
  sortAttribute?: string
  offset: number
  playerQuery: string
  compare: { id: number; playerId: number; name: string }[]
  selecting: boolean
  scroll: number
}

function defaults(): Session {
  return { position: '', draft: {}, minimum: '', maximum: '', minutes: '900', limit: '10',
    priorities: {}, sort: 'score', compare: [], selecting: false, scroll: 0, offset: 0, playerQuery: '' }
}

function read(key: string): Session {
  try {
    const raw = sessionStorage.getItem(key)
    if (raw) {
      const saved: Session = JSON.parse(raw)
      return { ...defaults(), ...saved, compare: (saved.compare ?? []).filter(item => typeof item?.playerId === "number") }
    }
  } catch { /* Storage may be unavailable. */ }
  return defaults()
}

function save(key: string, value: Session) {
  try { sessionStorage.setItem(key, JSON.stringify(value)) } catch { /* Keep the active form usable. */ }
}

const resultKey = (request?: RecruitmentRequest) => ['recruitment-search', 'ranked-pages', request]

const evidenceLabels: Record<string, string> = {
  verified_direct: 'Established primary family', verified_versatile: 'Established secondary family',
  inferred: 'Statistically inferred',
}

export function Recruitment({ assistant = false }: { assistant?: boolean }) {
  const key = assistant ? `${storageKey}:assistant` : storageKey
  const [session, setSession] = useState(() => read(key))
  const queryClient = useQueryClient()
  const [inspecting, setInspecting] = useState<RecruitmentRecommendation>()
  const current = useRef(session)
  const scroll = useRef(session.scroll)
  const restored = useRef(false)
  const dataset = useDataset()
  const options = useQuery({ queryKey: ['recruitment-options'], queryFn: api.recruitmentOptions })
  const playerQuery = useDebounced(session.playerQuery.trim(), 300)
  const request = session.submitted && { ...session.submitted, offset: session.offset, sort: session.sort, sort_attribute: session.sortAttribute,
    player_query: playerQuery || undefined, include_analysis: true }
  const search = useQuery({
    queryKey: resultKey(request), queryFn: () => api.recruit(request!),
    enabled: Boolean(request) && playerQuery === session.playerQuery.trim(), staleTime: Infinity, gcTime: 15 * 60_000, retry: false,
  })

  useLayoutEffect(() => {
    const track = () => { if (restored.current) scroll.current = window.scrollY }
    const store = () => save(key, { ...current.current, scroll: scroll.current })
    window.addEventListener('scroll', track, { passive: true })
    window.addEventListener('pagehide', store)
    return () => {
      window.removeEventListener('scroll', track)
      window.removeEventListener('pagehide', store)
      store()
    }
  }, [key])

  const ready = !session.submitted || !search.isPending
  useLayoutEffect(() => {
    if (ready && !restored.current && options.data && dataset.data) {
      window.scrollTo(0, scroll.current)
      restored.current = true
    }
  }, [ready, options.data, dataset.data])

  function update(patch: Partial<Session>) {
    const next = { ...current.current, ...patch }
    current.current = next
    setSession(next)
    save(key, { ...next, scroll: scroll.current })
  }

  function reset() {
    scroll.current = 0
    window.scrollTo(0, 0)
    const initial = defaults()
    current.current = initial
    setSession(initial)
    setInspecting(undefined)
    save(key, initial)
  }

  function acceptAssistant(submitted: RecruitmentRequest, results: RecruitmentResult) {
    const spec = { ...submitted, offset: 0, sort: 'score' as const, sort_attribute: undefined, player_query: undefined, include_analysis: true }
    queryClient.setQueryData(resultKey(spec), results)
    update({ submitted: spec, compare: [], selecting: false, offset: 0, sort: 'score', sortAttribute: undefined, playerQuery: '' })
  }

  function edit(patch: Partial<Session>) {
    update({ ...patch, submitted: undefined, compare: [], selecting: false, offset: 0, playerQuery: '' })
  }

  function filter(key: keyof Draft, value: string) {
    edit({ draft: { ...session.draft, [key]: value } })
  }

  const leagueDirectory = dataset.data?.scouting_clubs ?? []
  const leagues = [...new Map(leagueDirectory.map(club => [club.competition_id, club.competition]))]
  const leagueIds = session.leagueIds ?? leagues.map(([id]) => id)
  const clubs = leagueDirectory.filter(club => leagueIds.includes(club.competition_id))
  const season = session.season ?? options.data?.seasons[0] ?? ''
  const cutoff = session.draft.valuation_as_of ?? dataset.data?.valuation_as_of ?? ''
  const available = options.data?.positions[assistant ? session.submitted?.position ?? '' : session.position]
  const checked = scoutFilters(session.draft, cutoff)
  const minimum = eurosFromMillions(session.minimum)
  const maximum = eurosFromMillions(session.maximum)
  const minutes = Number(session.minutes)
  const limit = Number(session.limit)
  const error = checked.error || minimum.error || maximum.error
    || (minimum.euros !== undefined && maximum.euros !== undefined && minimum.euros > maximum.euros
      ? 'Minimum market value must not exceed maximum market value.' : '')
    || (!Number.isInteger(minutes) || minutes < 1 || minutes > 5000 ? 'Enter minimum minutes from 1 to 5,000.' : '')
    || (!Number.isInteger(limit) || limit < 1 || limit > 25 ? 'Enter a maximum of 1 to 25 recommendations.' : '')
    || (dataset.data && !leagueIds.length ? 'Select at least one league.' : '')
    || (cutoff && !validCutoff(cutoff) ? 'Enter a valid valuation date.' : '')
  const activeFilters = Object.keys(checked.filters ?? {}).length + Number(minimum.euros !== undefined)
    + Number(maximum.euros !== undefined) + Number(session.leagueIds !== undefined) + Number(minutes !== 900)
    + Number(session.season !== undefined) + Number(Boolean(session.draft.valuation_as_of))
  const rows = playerQuery === session.playerQuery.trim() ? search.data?.recommendations ?? [] : []
  const labels = Object.fromEntries((available?.attributes ?? []).map(attribute => [attribute.name, attribute.label]))
  const attributeSorts = Object.keys(session.submitted?.priorities ?? {}).filter(name => session.submitted?.priorities[name])
  const sortField = (Object.keys(sortFields) as (keyof typeof sortFields)[]).find(key =>
    sortFields[key].asc === session.sort || sortFields[key].desc === session.sort)
  const direction = (sortField ? sortFields[sortField].asc === session.sort : session.sort === 'attribute_asc') ? 'asc' : 'desc'
  function changeSort(field: string, order: 'asc' | 'desc') {
    const definition = sortFields[field as keyof typeof sortFields]
    update({ sort: definition ? definition[order] : order === 'asc' ? 'attribute_asc' : 'attribute_desc',
      sortAttribute: definition ? undefined : field, offset: 0 })
  }
  function toggleCompare(item: RecruitmentRecommendation) {
    const { profile_id: id, player } = item.profile
    const picked = current.current.compare
    const existing = picked.some(entry => entry.playerId === player.id)
    if (existing) update({ compare: picked.filter(entry => entry.playerId !== player.id) })
    else if (picked.length < 3) update({ compare: [...picked, { id, playerId: player.id, name: player.display_name }] })
  }

  const comparisonParams = new URLSearchParams(session.compare.map(entry => ['profile_id', String(entry.id)]))
  if (session.submitted) {
    comparisonParams.set('template', session.submitted.position)
    const ids = session.submitted.competition_ids
    comparisonParams.set('scope', ids?.length === 1 ? String(ids[0]) : 'pooled')
  }
  const columns = [
    ...(session.selecting ? ['Select'] : []), 'Rank', 'Player', 'Season', 'League', 'Age', 'Nationality', 'Position',
    'Minutes', 'Market valuation', 'Recruitment score', ...attributeSorts.map(name => labels[name] ?? name), 'Actions',
  ]
  const firstNumber = session.selecting ? 1 : 0
  const numeric = [0,4,7,8,9,...attributeSorts.map((_, index) => 10 + index)].map(index => index + firstNumber)
  const briefConstraints = [
    ...ageFilters.flatMap(([field, label]) => checked.filters?.[field] !== undefined ? [label + ' ' + checked.filters[field]] : []),
    ...(minimum.euros !== undefined ? ['From ' + compactMoney(minimum.euros)] : []),
    ...(maximum.euros !== undefined ? ['Up to ' + compactMoney(maximum.euros)] : []),
    ...(session.leagueIds ? [leagueIds.length + ' selected leagues'] : []),
    ...(session.draft.club_id ? [clubs.find(club => String(club.id) === session.draft.club_id)?.name] : []),
    checked.filters?.nationality,
    ...(Number.isInteger(minutes) && minutes >= 1 ? [number(minutes) + '+ minutes'] : []),
  ].filter(Boolean)

  return <div className={assistant ? 'intelligence-workspace' : 'intelligence-workspace scouting-filters'}>
    <Heading title={assistant ? 'Recruitment Assistant' : 'Recruitment Intelligence'}
      description={assistant ? undefined : 'Build your ideal player profile and discover statistical matches.'}
      action={assistant ? undefined : <button className="button" type="button" onClick={reset}>Clear All</button>} />
    {options.isError && <Status error={options.error} retry={() => options.refetch()} />}
    {dataset.isError && <Status error={dataset.error} retry={() => dataset.refetch()} />}
    {assistant ? <RecruitmentConversation previous={session.submitted} position={available?.label}
      leagues={search.data?.leagues} clubs={leagueDirectory} labels={labels} onResults={acceptAssistant} onReset={reset} />
      : <section className="panel intelligence-panel">
      <form className="intelligence-form" onSubmit={event => {
        event.preventDefault()
        if (error || !available || !season || !validCutoff(cutoff) || !Object.values(session.priorities).some(Boolean)) return
        const next = { position: session.position, season, priorities: session.priorities, competition_ids: [...leagueIds].sort((a,b) => a-b),
          club_id: checked.filters?.club_id, nationality: checked.filters?.nationality,
          min_age: checked.filters?.min_age, max_age: checked.filters?.max_age, min_value_eur: minimum.euros,
          max_value_eur: maximum.euros, min_minutes: minutes, valuation_as_of: cutoff, limit }
        update({ submitted: next, compare: [], selecting: false, offset: 0, sort: 'score', sortAttribute: undefined, playerQuery: '' })
      }}>
        <fieldset className="scouting-choice">
          <legend>01 — Target Position</legend>
          <div className="scouting-choice-grid position-options">
            {Object.entries(options.data?.positions ?? {}).map(([id, position]) =>
              <ScoutingChoiceCard key={id} name="target-position" value={id} checked={id === session.position}
                onSelect={() => edit({ position: id, priorities: {} })} title={position.label}
                icon={<span className="position-code">{id === 'wing' ? 'WG' : id.toUpperCase()}</span>} />)}
          </div>
        </fieldset>
        <div className="intelligence-heading"><h2>02 — Recruitment Constraints</h2><small>{activeFilters} active filters</small></div>
        <div className="filter-grid scouting-filter-grid">
          <ScoutingLeagues leagues={leagues} selected={leagueIds} onToggle={id => {
            const next = leagueIds.includes(id) ? leagueIds.filter(value => value !== id) : [...leagueIds, id]
            const keepClub = clubs.some(club => String(club.id) === session.draft.club_id && next.includes(club.competition_id))
            edit({ leagueIds: next, draft: { ...session.draft, club_id: keepClub ? session.draft.club_id : undefined } })
          }} />
          <ScoutingRange label="Age range (years)" fields={ageFilters.map(([key, label]) => ({ label, value: session.draft[key] ?? '', onChange: value => filter(key, value) }))} />
          <ScoutingRange label="Budget range (€M)" fields={(['minimum', 'maximum'] as const).map(key => ({
            label: (key === 'minimum' ? 'Minimum' : 'Maximum') + ' market value (€M)', value: session[key], inputMode: 'decimal',
            onChange: value => edit({ [key]: value }),
          }))} />
          <label>Minimum minutes<input type="number" min="1" max="5000" value={session.minutes} onChange={event => edit({ minutes: event.target.value })} /></label>
        </div>
        <ScoutingDisclosure label="Additional Constraints">
          <label>Historical season<select value={season} onChange={event => edit({ season: event.target.value })}>
            {options.data?.seasons.map(item => <option key={item}>{item}</option>)}
          </select></label>
          <ClubPicker clubs={clubs.map(club => [club.id, club.name])} value={session.draft.club_id ?? ''} onChange={value => filter('club_id', value)} />
          <label>Nationality code<input placeholder="e.g. ESP" maxLength={80} value={session.draft.nationality ?? ''} onChange={event => filter('nationality', event.target.value)} /></label>
          <label>Valuation as of<input type="date" value={cutoff} onChange={event => filter('valuation_as_of', event.target.value)} /></label>
        </ScoutingDisclosure>
        <h2>03 — Attribute Priorities</h2>
        {!available && <p className="data-note">Select a target position to see its supported attributes.</p>}
        {available && <>
          <ScoutingDisclosure label="How attribute priorities work" filters={false}>
            <p>Essential is the highest scoring priority. Only recruitment requirements act as hard filters.</p>
          </ScoutingDisclosure>
          {[false, true].map(additional => {
            const items = available.attributes.filter(attribute => Boolean(attribute.additional) === additional)
            if (!items.length) return null
            const controls = <div className="priority-grid">{items.map(attribute => <fieldset className="priority-card" key={attribute.name}>
              <legend>{attribute.label}</legend>
              <div className="priority-segments">{priorities.map((label, index) => <label key={label}>
                <input type="radio" name={'priority-' + attribute.name} checked={(session.priorities[attribute.name] ?? 0) === index}
                  onChange={() => edit({ priorities: { ...session.priorities, [attribute.name]: index } })} />
                <span>{label}</span>
              </label>)}</div>
              <small className="cell-note">{attribute.metrics.map(metric => metric.name + (metric.direction === 'lower' ? ' (lower is better)' : '')).join(' · ')}</small>
              {attribute.limitation && <small className="cell-note">{attribute.limitation}</small>}
            </fieldset>)}</div>
            return additional ? <details className="scouting-disclosure" key="additional"><ScoutingSummary>Additional attributes</ScoutingSummary>{controls}</details>
              : <div key="defaults">{controls}</div>
          })}
        </>}
        {error && <p className="inline-error" role="alert">{error}</p>}
        <div className="intelligence-heading brief-summary">
          <div><strong>{available?.label ?? 'Position required'} · {Object.values(session.priorities).filter(Boolean).length} active priorities</strong>
            {briefConstraints.length > 0 && <p className="data-note">{briefConstraints.join(' · ')}</p>}</div>
          <button className="button primary" disabled={!available || !season || !cutoff || !Object.values(session.priorities).some(Boolean) || Boolean(error) || search.isFetching}>
            {search.isFetching ? 'Finding matching players…' : 'Find Matching Players'}
          </button>
        </div>
      </form>
    </section>}

    {session.submitted ? <section className="panel intelligence-results">
      <ResultsToolbar title={search.data ? search.data.matching_ranked + ' matches · ' + search.data.total_ranked + ' distinct players ranked' : 'Ranked recommendations'}>
          <label className="inline-field">Sort by <select value={sortField ?? session.sortAttribute}
            onChange={event => changeSort(event.target.value, direction)}>
            {Object.entries(sortFields).map(([key, field]) => <option key={key} value={key}>{field.label}</option>)}
            {attributeSorts.map(name => <option key={name} value={name}>{labels[name] ?? name} score</option>)}
          </select></label>
          <label className="inline-field">Sort order <select value={direction}
            onChange={event => changeSort(sortField ?? session.sortAttribute ?? 'score', event.target.value === 'asc' ? 'asc' : 'desc')}>
            <option value="desc">{sortField === 'name' ? 'Z to A' : 'High to low'}</option>
            <option value="asc">{sortField === 'name' ? 'A to Z' : 'Low to high'}</option>
          </select></label>
      </ResultsToolbar>
      <ResultsSearch value={session.playerQuery} onChange={value => update({ playerQuery: value, offset: 0 })} />
      {search.isPending || playerQuery !== session.playerQuery.trim() ? <ResultsState loading />
        : search.isError ? <ResultsState error={search.error} retry={() => search.refetch()} />
        : search.data && <>
          <p className="data-note">{search.data.cohort_size} reference profiles · {search.data.season} · {search.data.min_cohort_minutes}+ reference minutes
            {' · '}{search.data.leagues.join(', ')}
            {' · '}Valuations as of {dateLabel(search.data.valuation_as_of)}
            {search.data.valuation_provider && <> · {valuationSourceLabel(search.data.valuation_provider)}</>}</p>
          <p className="data-note">{search.data.hard_filtered_count} hard-filter profiles · {search.data.candidate_count} position-compatible profiles
            {' · '}{search.data.scored_count} scored profiles · {search.data.incomplete_count} excluded
            {' · '}{search.data.exclusions.missing} missing only · {search.data.exclusions.exposure} exposure only · {search.data.exclusions.both} both</p>
          {search.data.incomplete_count > 0 && <details>
            <ScoutingSummary>Exclusions by attribute</ScoutingSummary>
            <ul>{Object.entries(search.data.exclusions_by_attribute).map(([name, counts]) => <li key={name}>
              {labels[name] ?? name} · {counts.missing} missing only · {counts.exposure} exposure only · {counts.both} both
            </li>)}</ul>
            <p className="data-note">One profile can affect several attributes. The overall counts above count each profile once.</p>
          </details>}
          {search.data.unscored_matches.length > 0 && <div>
            <h3>Matching profiles without a score</h3>
            <ul>{search.data.unscored_matches.map(item => <li key={item.profile.profile_id}>
              {item.profile.player.display_name} · {item.profile.club} · {Object.entries(item.reasons)
                .map(([name, reasons]) => `${labels[name] ?? name}: ${reasons.map(reason => reason === 'missing' ? 'missing observations' : 'insufficient attempts').join(' and ')}`)
                .join(' · ')}
            </li>)}</ul>
          </div>}
          <ul className="comparison-warnings">{search.data.warnings.map(warning => <li key={warning}>{warning}</li>)}</ul>
          {search.data.empty_reason ? <ResultsState empty={search.data.empty_reason} /> : <>
            <PlayerResultsTable label="Recruitment recommendations" columns={columns} numeric={numeric}>
                {rows.map((item, index) => {
                  const row = item.profile
                  const id = row.profile_id
                  const selected = session.compare.some(entry => entry.playerId === row.player.id)
                  return <tr key={id} className={selected ? "recruitment-selected" : undefined}>
                    {session.selecting && <td><input type="checkbox" aria-label={`Select ${row.player.display_name} for comparison`}
                      checked={selected} disabled={!selected && session.compare.length >= 3}
                      onChange={() => toggleCompare(item)} /></td>}
                    <td className="numeric">{session.offset + index + 1}{item.rank !== session.offset + index + 1 &&
                      <small className="cell-note">Original {item.rank}</small>}</td>
                    <PlayerResultIdentity row={row} onInspect={() => setInspecting(item)} />
                    <td>{row.season}</td><td>{row.competition}</td><td className="numeric">{ageLabel(row, true)}</td><td>{row.player.nationality ?? '—'}</td>
                    <td>{item.position_evidence?.primary_position ?? role(row.position)}
                      <small className="cell-note">{evidenceLabels[item.compatibility.status]}</small></td>
                    <td className="numeric">{number(row.minutes)}</td><td className="numeric"><EligibleEstimate item={row.eligible_valuation} /></td>
                    <td className="numeric">{item.score.toFixed(1)} / 100</td>
                    {attributeSorts.map(name => <td className="numeric" key={name}>{number(item.attributes.find(attribute => attribute.name === name)?.score ?? null)}</td>)}
                    <td className="recruitment-actions-cell"><div className="row-actions">
                      <SaveButton playerId={row.player.id} compact confirmPulse />
                      <button type="button" className="button" onClick={() => setInspecting(item)}>Score breakdown</button>
                    </div></td>
                  </tr>
                })}
            </PlayerResultsTable>
            {rows.length > 0 && <ResultsPager offset={session.offset} size={request!.limit} count={rows.length} total={search.data.matching_ranked}
              sizes={Array.from({ length: 25 }, (_, index) => index + 1)}
              onPage={offset => update({ offset })}
              onSize={limit => update({ submitted: { ...session.submitted!, limit }, limit: String(limit), offset: 0 })} />}
          </>}
        </>}
    </section> : !assistant && <ResultsState empty="Set your priorities and choose Find Matching Players." />}
    {session.selecting && <section className="recruitment-selection panel" aria-label="Comparison selection">
      <strong aria-live="polite">{session.compare.length} of 3 selected</strong>
      <ul>{session.compare.map(entry => <li key={entry.playerId}>{entry.name}
        <button type="button" className="text-button" aria-label={`Remove ${entry.name} from comparison`}
          onClick={() => update({ compare: current.current.compare.filter(candidate => candidate.playerId !== entry.playerId) })}>Remove</button>
      </li>)}</ul>
      <div className="row-actions">
        <button type="button" className="button" onClick={() => update({ selecting: false, compare: [] })}>Cancel</button>
        {session.compare.length >= 2
          ? <Link className="button primary" to={`/compare?${comparisonParams}`} onClick={() => {
            scroll.current = window.scrollY
            update({})
          }}>Compare players</Link>
          : <button type="button" className="button primary" disabled>Compare players</button>}
      </div>
    </section>}
    {inspecting && <RecruitmentAnalysis key={inspecting.profile.profile_id} item={inspecting} labels={labels}
      canCompare={session.compare.length < 3 || session.compare.some(entry => entry.playerId === inspecting.profile.player.id)}
      onCompare={() => {
        if (!current.current.compare.some(entry => entry.playerId === inspecting.profile.player.id)) toggleCompare(inspecting)
        update({ selecting: true })
        setInspecting(undefined)
      }} close={() => setInspecting(undefined)} />}
  </div>
}
