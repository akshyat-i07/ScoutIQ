import { useQuery } from '@tanstack/react-query'
import { Fragment, useLayoutEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import type { RecruitmentRequest } from '../api'
import { Heading, PlayerName, SaveButton, Status } from '../components/Ui'
import { EligibleEstimate } from '../components/Valuation'
import { ageLabel, dateLabel, number, role, valuationSourceLabel } from '../format'
import { validCutoff } from '../search'
import { useDataset } from '../state'
import { ageFilters, eurosFromMillions, scoutFilters } from './explorerFilters'
import type { Draft } from './explorerFilters'

const storageKey = 'scoutiq:recruitment:v1'
const priorities = ['Not required', 'Low', 'Medium', 'High', 'Essential']
const sortLabels = {
  score: 'Recruitment score — Highest first', age_asc: 'Age — Youngest first', age_desc: 'Age — Oldest first',
  value_asc: 'Market value — Lowest first', value_desc: 'Market value — Highest first',
  minutes: 'Minutes played — Highest first', name: 'Player name — A to Z',
}
type Sort = keyof typeof sortLabels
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
  expanded?: number
  compare: number[]
  scroll: number
}

function defaults(): Session {
  return { position: '', draft: {}, minimum: '', maximum: '', minutes: '900', limit: '10',
    priorities: {}, sort: 'score', compare: [], scroll: 0 }
}

function read(): Session {
  try {
    const raw = sessionStorage.getItem(storageKey)
    if (raw) return { ...defaults(), ...JSON.parse(raw) }
  } catch { /* Storage may be unavailable. */ }
  return defaults()
}

function save(value: Session) {
  try { sessionStorage.setItem(storageKey, JSON.stringify(value)) } catch { /* Keep the active form usable. */ }
}

function compareNumber(a: number | null | undefined, b: number | null | undefined, descending = false) {
  if (a == null) return b == null ? 0 : 1
  if (b == null) return -1
  return descending ? b - a : a - b
}

const names = new Intl.Collator('en', { sensitivity: 'base' })
const evidenceLabels: Record<string, string> = {
  verified_direct: 'Established primary family', verified_versatile: 'Established secondary family',
  inferred: 'Statistically inferred',
}

export function Recruitment() {
  const [session, setSession] = useState(read)
  const current = useRef(session)
  const scroll = useRef(session.scroll)
  const restored = useRef(false)
  const dataset = useDataset()
  const options = useQuery({ queryKey: ['recruitment-options'], queryFn: api.recruitmentOptions })
  const search = useQuery({
    queryKey: ['recruitment-search', session.submitted], queryFn: () => api.recruit(session.submitted!),
    enabled: Boolean(session.submitted), staleTime: Infinity, gcTime: 15 * 60_000, retry: false,
  })

  useLayoutEffect(() => {
    const track = () => { if (restored.current) scroll.current = window.scrollY }
    const store = () => save({ ...current.current, scroll: scroll.current })
    window.addEventListener('scroll', track, { passive: true })
    window.addEventListener('pagehide', store)
    return () => {
      window.removeEventListener('scroll', track)
      window.removeEventListener('pagehide', store)
      store()
    }
  }, [])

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
    save({ ...next, scroll: scroll.current })
  }

  function edit(patch: Partial<Session>) {
    update({ ...patch, submitted: undefined, compare: [], expanded: undefined })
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
  const available = options.data?.positions[session.position]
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
    + Number(limit !== 10) + Number(session.season !== undefined) + Number(Boolean(session.draft.valuation_as_of))
  const rows = (search.data?.recommendations ?? []).map((item, backendRank) => ({ item, backendRank }))
    .sort((a,b) => {
      const x = a.item.profile, y = b.item.profile
      const aValue = x.eligible_valuation?.amount_eur, bValue = y.eligible_valuation?.amount_eur
      const comparison = {
        score: () => b.item.score - a.item.score,
        age_asc: () => compareNumber(x.approximate_age, y.approximate_age),
        age_desc: () => compareNumber(x.approximate_age, y.approximate_age, true),
        value_asc: () => compareNumber(aValue, bValue),
        value_desc: () => compareNumber(aValue, bValue, true),
        minutes: () => y.minutes - x.minutes,
        name: () => names.compare(x.player.display_name, y.player.display_name),
      }
      return comparison[session.sort]() || a.backendRank - b.backendRank
    })

  const comparisonUrl = '/compare?' + new URLSearchParams(session.compare.map(id => ['profile_id', String(id)]))
  return <>
    <Heading title="Recruitment intelligence" description="Rank historical players against your constraints and statistical priorities."
      action={<button className="button" type="button" onClick={() => {
        scroll.current = 0
        window.scrollTo(0, 0)
        const initial = defaults()
        current.current = initial
        setSession(initial)
        save(initial)
      }}>Clear All</button>} />
    {options.isError && <Status error={options.error} retry={() => options.refetch()} />}
    {dataset.isError && <Status error={dataset.error} retry={() => dataset.refetch()} />}
    <section className="panel">
      <form className="budget-form" onSubmit={event => {
        event.preventDefault()
        if (error || !available || !season || !validCutoff(cutoff) || !Object.values(session.priorities).some(Boolean)) return
        const next = { position: session.position, season, priorities: session.priorities, competition_ids: [...leagueIds].sort((a,b) => a-b),
          club_id: checked.filters?.club_id, nationality: checked.filters?.nationality,
          min_age: checked.filters?.min_age, max_age: checked.filters?.max_age, min_value_eur: minimum.euros,
          max_value_eur: maximum.euros, min_minutes: minutes, valuation_as_of: cutoff, limit }
        update({ submitted: next, expanded: undefined, compare: [] })
      }}>
        <div className="panel-heading"><h2>Recruitment requirements</h2><small>{activeFilters} active filters</small></div>
        <div className="filter-grid">
          <label>Target position<select value={session.position} onChange={event => edit({ position: event.target.value, priorities: {} })}>
            <option value="">Select a position</option>
            {Object.entries(options.data?.positions ?? {}).map(([id, position]) => <option key={id} value={id}>{position.label}</option>)}
          </select></label>
          <label>Historical season<select value={season} onChange={event => edit({ season: event.target.value })}>
            {options.data?.seasons.map(item => <option key={item}>{item}</option>)}
          </select></label>
          <details className="league-picker"><summary>Leagues <span className="cell-note">{leagueIds.length} selected</span></summary>
            <fieldset aria-label="Leagues">
              {leagues.map(([id, name]) => <label key={id}><input type="checkbox" checked={leagueIds.includes(id)} onChange={() => {
                const next = leagueIds.includes(id) ? leagueIds.filter(value => value !== id) : [...leagueIds, id]
                const keepClub = clubs.some(club => String(club.id) === session.draft.club_id && next.includes(club.competition_id))
                edit({ leagueIds: next, draft: { ...session.draft, club_id: keepClub ? session.draft.club_id : undefined } })
              }} />{name}</label>)}
            </fieldset>
          </details>
          <label>Club<select value={session.draft.club_id ?? ''} onChange={event => filter('club_id', event.target.value)}>
            <option value="">All clubs</option>
            {clubs.map(club => <option key={club.id} value={club.id}>{club.name}</option>)}
          </select></label>
          <label>Nationality code<input placeholder="e.g. ESP" maxLength={80} value={session.draft.nationality ?? ''} onChange={event => filter('nationality', event.target.value)} /></label>
          {ageFilters.map(([key, label]) => <label key={key}>{label}<input inputMode="numeric" value={session.draft[key] ?? ''} onChange={event => filter(key, event.target.value)} /></label>)}
          <label>Minimum market value (€M)<input inputMode="decimal" value={session.minimum} onChange={event => edit({ minimum: event.target.value })} /></label>
          <label>Maximum market value (€M)<input inputMode="decimal" value={session.maximum} onChange={event => edit({ maximum: event.target.value })} /></label>
          <label>Minimum minutes<input type="number" min="1" max="5000" value={session.minutes} onChange={event => edit({ minutes: event.target.value })} /></label>
          <label>Valuation as of<input type="date" value={cutoff} onChange={event => filter('valuation_as_of', event.target.value)} /></label>
          <label>Maximum recommendations<input type="number" min="1" max="25" value={session.limit} onChange={event => edit({ limit: event.target.value })} /></label>
        </div>
        {available && <>
          <div className="panel-heading"><h2>Desired playing characteristics</h2></div>
          <p className="data-note">Essential is the highest scoring priority. Only recruitment requirements act as hard filters.</p>
          <div className="filter-grid">{available.attributes.map(attribute => <label key={attribute.name}>
            <span>{attribute.name}</span>
            <select aria-label={attribute.name} value={session.priorities[attribute.name] ?? 0} onChange={event =>
              edit({ priorities: { ...session.priorities, [attribute.name]: Number(event.target.value) } })}>
              {priorities.map((label, index) => <option key={label} value={index}>{label}</option>)}
            </select>
            <small className="cell-note">{attribute.metrics.map(metric => metric.name + (metric.direction === 'lower' ? ' (lower is better)' : '')).join(' · ')}</small>
          </label>)}</div>
        </>}
        {error && <p className="inline-error" role="alert">{error}</p>}
        <button className="button primary" disabled={!available || !season || !cutoff || !Object.values(session.priorities).some(Boolean) || Boolean(error) || search.isFetching}>Find Players</button>
      </form>
    </section>

    {!session.submitted ? <Status empty="Set your priorities and choose Find Players." />
      : search.isPending || search.isError ? <Status loading={search.isPending} error={search.error} retry={() => search.refetch()} />
      : search.data && <section className="panel dashboard-section">
        <div className="panel-heading"><h2>Ranked recommendations</h2>
          <span>{rows.length} shown · {search.data.scored_count} scored profiles</span>
          <label className="inline-field">Sort by <select value={session.sort} onChange={event => update({ sort: event.target.value as Sort })}>
            {Object.entries(sortLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          </select></label>
          {session.compare.length >= 2 && <Link className="button" to={comparisonUrl}>Compare selected ({session.compare.length})</Link>}
        </div>
        <p className="data-note">{search.data.cohort_size} role-compatible reference profiles · {search.data.season} · {search.data.min_cohort_minutes}+ minutes
          {' · '}{search.data.leagues.join(', ')}
          {' · '}Valuations as of {dateLabel(search.data.valuation_as_of)}
          {search.data.valuation_provider && <> · {valuationSourceLabel(search.data.valuation_provider)}</>}
          {search.data.incomplete_count > 0 && <> · {search.data.incomplete_count} excluded for incomplete statistics</>}
        </p>
        <ul className="comparison-warnings">{search.data.warnings.map(warning => <li key={warning}>{warning}</li>)}</ul>
        {search.data.empty_reason ? <Status empty={search.data.empty_reason} /> : <div className="table-scroll" role="region" aria-label="Recruitment recommendations" tabIndex={0}>
          <table><thead><tr>{['Rank', 'Player', 'Club', 'League', 'Age', 'Position', 'Minutes', 'Market valuation', 'Recruitment score', 'Actions']
            .map(label => <th key={label} scope="col">{label}</th>)}</tr></thead>
            <tbody>{rows.map(({ item }, index) => {
              const row = item.profile
              const id = row.profile_id
              const selected = session.compare.includes(id)
              const expanded = session.expanded === id
              return <Fragment key={id}>
                <tr><td>{index + 1}</td><td><PlayerName row={row} /></td><td>{row.club}</td><td>{row.competition}</td>
                  <td>{ageLabel(row, true)}</td><td>{item.position_evidence?.primary_position ?? role(row.position)}
                    <small className="cell-note">{evidenceLabels[item.compatibility.status]}</small></td>
                  <td>{number(row.minutes)}</td><td><EligibleEstimate item={row.eligible_valuation} /></td>
                  <td>{item.score.toFixed(1)} / 100</td><td><div className="row-actions">
                    <SaveButton playerId={row.player.id} compact />
                    <label><input type="checkbox" aria-label={`Compare ${row.player.display_name}`} checked={selected}
                      disabled={!selected && session.compare.length >= 3} onChange={() => update({
                        compare: selected ? session.compare.filter(value => value !== id) : [...session.compare, id],
                      })} /> Compare</label>
                    <button type="button" className="button" aria-expanded={expanded} onClick={() => update({ expanded: expanded ? undefined : id })}>Score breakdown</button>
                  </div></td>
                </tr>
                {expanded && <tr><td colSpan={10} className="similarity-explanation">
                  <p>{item.score.toFixed(1)} / 100 · Strongest {item.strongest} · Weakest {item.weakest} · {item.observed_metrics} active metrics observed</p>
                  <p>{item.compatibility.explanation}</p>
                  {Boolean(item.position_evidence?.distribution.length) && <p className="data-note">Recorded starting positions · {item.position_evidence?.distribution
                    .map(position => `${position.position} ${position.starts} starts (${(position.share * 100).toFixed(1)}%)`).join(' · ')}</p>}
                  <div className="similarity-explanation-grid">{item.attributes.map(attribute => <section key={attribute.name}>
                    <h3>{attribute.name}</h3><small>{attribute.score.toFixed(1)} / 100 · {(attribute.weight * 100).toFixed(1)}% weight</small>
                    <progress max={100} value={attribute.score} aria-label={attribute.name} />
                    <ul>{attribute.metrics.map(metric => <li key={metric.key}>{metric.name} · {number(metric.value)} {metric.unit}
                      {' · '}{metric.percentile.toFixed(1)} percentile · {metric.reference_count} observed reference profiles</li>)}</ul>
                  </section>)}</div>
                </td></tr>}
              </Fragment>
            })}</tbody>
          </table>
        </div>}
      </section>}
  </>
}
