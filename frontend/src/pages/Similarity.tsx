import { ChartNoAxesCombined, Globe, Scale } from 'lucide-react'
import { useQuery } from '@tanstack/react-query'
import { Fragment, useEffect, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { api } from '../api'
import type { FeatureDifference, Performance, SimilarityRanking } from '../api'
import { PlayerSearch } from '../components/PlayerSearch'
import { Heading, SaveButton, Status } from '../components/Ui'
import { PlayerResultIdentity, PlayerResultsTable, ResultsPager, ResultsState, ResultsToolbar } from '../components/PlayerResults'
import { ScoutingChoiceCard, ScoutingDisclosure, ScoutingLeagues, ScoutingRange } from '../components/ScoutingFields'
import { ClubPicker } from '../components/ClubPicker'
import './intelligence.css'
import { EligibleEstimate, LatestValue } from '../components/Valuation'
import { ageLabel, dateLabel, number, role, valuationSourceLabel } from '../format'
import { validCutoff } from '../search'
import { profileQuery, useDataset } from '../state'
import { ageFilters, eurosFromMillions, scoutFilters } from './explorerFilters'
import type { Draft } from './explorerFilters'
import { similarityCache, similaritySorts, useSimilarityScroll, useSimilaritySession } from './similaritySession'

type Sort = keyof typeof similaritySorts
const rankingLabels: Record<SimilarityRanking, string> = {
  pure: 'Pure Statistical Similarity',
  balanced: 'Balanced Similarity',
  same_league: 'Prioritize Same League',
}
const alphabetical = new Intl.Collator('en', { sensitivity: 'base' })
function compareNumbers(a: number | null | undefined, b: number | null | undefined, descending = false) {
  if (a == null) return b == null ? 0 : 1
  if (b == null) return -1
  return descending ? b - a : a - b
}

function FeatureList({ title, features }: { title: string; features: FeatureDifference[] }) {
  return <section><h3>{title}</h3><ul>{features.map((feature) => <li key={feature.metric}>
    <strong>{feature.metric}</strong> <span>{number(feature.reference)} → {number(feature.candidate)} {feature.unit}</span>
    <small className="cell-note">Reference to candidate · scaled gap {number(feature.scaled_gap)} SD</small>
  </li>)}</ul></section>
}

export function Similarity() {
  const dataset = useDataset()
  const state = useSimilaritySession()
  const [searchKey, setSearchKey] = useState(0)
  const [replacing, setReplacing] = useState(false)
  const { session, update, clear } = state
  const location = useLocation()
  const navigate = useNavigate()
  const incoming = location.state?.similarityReference as Performance | undefined
  useEffect(() => {
    if (!incoming) return
    const { profile_id, club, competition, competition_id, season, minutes, player } = incoming
    if (session.reference?.profile_id !== profile_id) {
      update({ reference: { profile_id, club, competition, competition_id, season, minutes,
        player: { id: player.id, display_name: player.display_name } }, analysisPosition: undefined, submitted: undefined, expanded: undefined })
    }
    navigate(location.pathname + location.search, { replace: true, preventScrollReset: true })
  }, [incoming, location.pathname, location.search, navigate, session.reference?.profile_id, update])
  const { reference, analysisPosition, leagueIds, sort, rankingMode, draft, budgets, minimumMinutes, topK, submitted, expanded } = session
  const cutoff = draft.valuation_as_of ?? dataset.data?.valuation_as_of ?? ''
  const results = useQuery({
    ...similarityCache, queryKey: ['similarity', 'lineup-positions', submitted], enabled: Boolean(submitted),
    // Let a keyed request finish across route transitions so a remount can reuse it.
    queryFn: () => api.similarity(submitted!),
  })
  const roleInfo = useQuery({
    ...similarityCache, queryKey: ['similarity-role', 'lineup-positions', reference?.profile_id],
    enabled: Boolean(reference && (!submitted || results.isError)),
    queryFn: () => api.similarityRole(reference!.profile_id),
  })
  const referenceProfile = useQuery({ ...profileQuery(reference?.player.id ?? 0), enabled: Boolean(reference) })
  const identity = referenceProfile.data?.performances.find(item => item.profile_id === reference?.profile_id)
  const currentRole = results.data?.analysis_role ?? roleInfo.data
  useSimilarityScroll(state, !dataset.isPending && (!submitted || !results.isPending))
  const directory = dataset.data?.scouting_clubs ?? []
  const leagues = [...new Map(directory.map((club) => [club.competition_id, club.competition]))]
  const selectedLeagues = leagueIds ?? leagues.map(([id]) => id)
  const clubs = directory.filter((club) => selectedLeagues.includes(club.competition_id))
  const allSelected = leagues.length > 0 && selectedLeagues.length === leagues.length
  const checked = scoutFilters(draft, cutoff)
  const low = eurosFromMillions(budgets.minimum)
  const high = eurosFromMillions(budgets.maximum)
  const minutes = Number(minimumMinutes)
  const limit = Number(topK)
  const budgetActive = low.euros !== undefined || high.euros !== undefined
  const error = checked.error || low.error || high.error
    || (low.euros !== undefined && high.euros !== undefined && low.euros > high.euros ? 'Minimum market value must not exceed maximum market value.' : '')
    || (!Number.isInteger(minutes) || minutes < 1 || minutes > 5000 ? 'Enter minimum minutes between 1 and 5,000.' : '')
    || (!Number.isInteger(limit) || limit < 1 || limit > 25 ? 'Enter between 1 and 25 recommendations.' : '')
    || (dataset.data && !validCutoff(cutoff) ? 'Enter a valid valuation date.' : '')
    || (budgetActive && dataset.data && !dataset.data.valuation_provider ? 'The valuation source is unavailable for budget filtering.' : '')
  function setField(key: keyof Draft, value: string) {
    update({ draft: { ...draft, [key]: value }, submitted: undefined, expanded: undefined })
  }

  function chooseLeagues(ids: number[]) {
    const clubMatches = directory.some((club) => String(club.id) === draft.club_id && ids.includes(club.competition_id))
    update({ leagueIds: ids.sort((a, b) => a - b), draft: clubMatches ? draft : { ...draft, club_id: '' },
      submitted: undefined, expanded: undefined })
  }

  const ordered = (results.data?.recommendations ?? []).map((record, index) => ({ record, originalRank: index + 1 }))
    .sort((a, b) => {
      const first = a.record.profile, second = b.record.profile
      const comparisons: Record<Sort, () => number> = {
        rank: () => a.originalRank - b.originalRank,
        similarity_desc: () => b.record.score - a.record.score, similarity_asc: () => a.record.score - b.record.score,
        age_asc: () => compareNumbers(first.approximate_age, second.approximate_age),
        age_desc: () => compareNumbers(first.approximate_age, second.approximate_age, true),
        value_asc: () => compareNumbers(first.eligible_valuation?.amount_eur, second.eligible_valuation?.amount_eur),
        value_desc: () => compareNumbers(first.eligible_valuation?.amount_eur, second.eligible_valuation?.amount_eur, true),
        minutes: () => second.minutes - first.minutes, minutes_asc: () => first.minutes - second.minutes,
        name: () => alphabetical.compare(first.player.display_name, second.player.display_name),
        name_desc: () => alphabetical.compare(second.player.display_name, first.player.display_name),
      }
      return comparisons[sort]() || a.originalRank - b.originalRank
    })

  const sortGroups = {
    rank: ['rank'], similarity: ['similarity_asc', 'similarity_desc'], age: ['age_asc', 'age_desc'],
    value: ['value_asc', 'value_desc'], minutes: ['minutes_asc', 'minutes'], name: ['name', 'name_desc'],
  } as const satisfies Record<string, readonly Sort[]>
  const sortNames = { rank: 'Ranking order', similarity: 'Similarity score', age: 'Age', value: 'Market valuation', minutes: 'Minutes played', name: 'Player name' }
  const sortGroup = (Object.keys(sortGroups) as (keyof typeof sortGroups)[]).find(key => (sortGroups[key] as readonly Sort[]).includes(sort)) ?? 'rank'
  const size = session.pageSize ?? 10
  const offset = Math.min(session.offset ?? 0, Math.max(0, Math.ceil(ordered.length / size) - 1) * size)
  const page = ordered.slice(offset, offset + size)
  const modeCards = [
    { id: 'pure', icon: ChartNoAxesCombined, title: 'Pure Statistical Similarity', detail: 'Prioritize statistical resemblance.' },
    { id: 'balanced', icon: Scale, title: 'Balanced Similarity', detail: 'Combine weighted style, statistical group agreement and a small same-league preference.' },
    { id: 'same_league', icon: Globe, title: 'Same League Preference', detail: 'Give greater preference to players from the reference league.' },
  ] as const

  return <div className="intelligence-workspace scouting-filters">
    <Heading title="Player Similarity" description="Discover players with comparable statistical profiles." action={<button className="button" onClick={() => {
      clear()
      setReplacing(false)
      setSearchKey((key) => key + 1)
    }}>Clear All</button>} />
    <section className="panel intelligence-panel">
      <form className="intelligence-form" onSubmit={(event) => {
        event.preventDefault()
        if (!reference || !currentRole?.template || !selectedLeagues.length || error || !validCutoff(cutoff) || !dataset.data) return
        const parameters = { ...checked.filters, profile_id: reference.profile_id, template: analysisPosition,
          competition_ids: [...selectedLeagues].sort((a, b) => a - b), min_minutes: minutes,
          top_k: limit, min_value_eur: low.euros, max_value_eur: high.euros, valuation_as_of: cutoff, ranking_mode: rankingMode }
        if (JSON.stringify(parameters) === JSON.stringify(submitted)) void results.refetch()
        update({ submitted: parameters, expanded: undefined, offset: 0 })
      }}>
        <section className="reference-card" aria-label="Reference Player">
          <div className="intelligence-heading"><h2>Reference Player</h2>{reference && <div className="row-actions">
            <button type="button" className="button" onClick={() => setReplacing(!replacing)}>{replacing ? 'Cancel replacement' : 'Replace Player'}</button>
            <Link className="button" state={{ profileOrigin: '/similarity' }}
              to={'/players/' + reference.player.id + '?profile=' + reference.profile_id}>View Profile</Link>
            <button type="button" className="button" onClick={() => {
              setReplacing(false)
              update({ reference: undefined, analysisPosition: undefined, submitted: undefined, expanded: undefined, offset: 0 })
            }}>Clear reference</button>
          </div>}</div>
          {!reference && <p className="data-note">Choose a club-season profile as the reference for the comparison.</p>}
        {(!reference || replacing) && <PlayerSearch key={searchKey} label="Find a reference player" onSelect={(row) => {
          setReplacing(false)
          const { profile_id, club, competition, competition_id, season, minutes, player } = row
          update({ reference: { profile_id, club, competition, competition_id, season, minutes,
            player: { id: player.id, display_name: player.display_name } }, analysisPosition: undefined, submitted: undefined, expanded: undefined })
        }} />}
        {reference && <div className="reference-identity intelligence-reveal"><h3><Link className="player-link" to={`/players/${reference.player.id}?profile=${reference.profile_id}`} state={{ profileOrigin: '/similarity' }}>{reference.player.display_name}</Link></h3><p>{reference.club} · {reference.competition} · {reference.season} · {number(reference.minutes)} minutes{identity && ' · ' + ageLabel(identity)}</p>
          <div className="reference-value"><small>Latest recorded estimate</small><LatestValue playerId={reference.player.id} /></div>
        </div>}
        {reference && (currentRole ? <p className="data-note" aria-label="Analysis role">
            Recorded primary {currentRole.position_evidence?.primary_position ?? role(currentRole.recorded_positions[0])}
            {Boolean(currentRole.position_evidence?.total_starts) && <> · {currentRole.position_evidence?.total_starts} recorded starts</>}
            {currentRole.recorded_positions.length > 1 && <> · Secondary groups {currentRole.recorded_positions.slice(1).map(role).join(', ')}</>}
            {' · '}Analysis role <strong>{currentRole.label}</strong>
            {' · '}{ { verified: 'Verified group', inferred: 'Statistically inferred', broad_fallback: 'Insufficient role evidence' }[currentRole.basis]}
            {currentRole.roles.length > 1 && <> · Other supported lenses {currentRole.roles.filter((item) => item.template !== currentRole.template).map((item) => item.label).join(', ')}</>}
            <small className="cell-note">{currentRole.explanation}
              {currentRole.roles.find((item) => item.template === currentRole.template)?.characteristics.map((trait) => ` · ${trait}`)}</small>
          </p> : roleInfo.isError ? <Status error={roleInfo.error} retry={() => roleInfo.refetch()} />
            : <p className="data-note" role="status">Resolving analysis role…</p>)}
        </section>
        <fieldset className="scouting-choice">
          <legend>Ranking mode</legend>
          <div className="scouting-choice-grid ranking-options">{modeCards.map(({ id, icon: Icon, title, detail }) =>
            <ScoutingChoiceCard key={id} name="similarity-mode" value={id} checked={id === rankingMode}
              onSelect={() => update({ rankingMode: id, sort: 'rank', expanded: undefined, submitted: undefined, offset: 0 })}
              icon={<Icon size={19} />} title={title} description={detail} />)}</div>
        </fieldset>
        <h2>Recruitment filters</h2>
        <div className="filter-grid scouting-filter-grid similarity-filters">
          {(currentRole?.position_evidence && Object.keys(currentRole.position_evidence.families).length > 1 ||
            analysisPosition) && <label>Analysis position<select value={analysisPosition ?? ''} onChange={(event) => {
              const template = event.target.value || undefined
              update({ analysisPosition: template, submitted: undefined, expanded: undefined })
            }}>
            <option value="">Automatic</option>
            {currentRole?.roles.filter((item) => currentRole.position_evidence?.families[item.template]).map((item) => {
              const evidence = currentRole.position_evidence!
              const starts = evidence.families[item.template]
              return <option key={item.template} value={item.template}>{item.label} · {starts} starts ({(100 * starts / evidence.total_starts).toFixed(1)}%)</option>
            })}
          </select></label>}
          <ScoutingLeagues leagues={leagues} selected={selectedLeagues}
            onToggleAll={() => chooseLeagues(allSelected ? [] : leagues.map(([id]) => id))}
            onToggle={id => chooseLeagues(selectedLeagues.includes(id)
              ? selectedLeagues.filter(item => item !== id) : [...selectedLeagues, id])} />
          <ClubPicker clubs={clubs.map(club => [club.id, club.name])} value={draft.club_id ?? ''} onChange={value => setField('club_id', value)} />
          <ScoutingRange label="Age range (years)" fields={ageFilters.map(([key, label]) => ({ label, value: draft[key] ?? '', onChange: value => setField(key, value) }))} />
          <ScoutingRange label="Budget range (€M)" fields={(['minimum', 'maximum'] as const).map(key => ({
            label: (key === 'minimum' ? 'Minimum' : 'Maximum') + ' market value (€M)', value: budgets[key], inputMode: 'decimal',
            onChange: value => update({ budgets: { ...budgets, [key]: value }, submitted: undefined, expanded: undefined }),
          }))} />
          <label>Minimum minutes<input type="number" min="1" max="5000" value={minimumMinutes}
            onChange={(event) => { update({ minimumMinutes: event.target.value, submitted: undefined, expanded: undefined }) }} /></label>
          <label>Valuation as of<input type="date" min="1800-01-01" value={cutoff} onChange={(event) => setField('valuation_as_of', event.target.value)} /></label>
          <label>Recommendations<input type="number" min="1" max="25" value={topK}
            onChange={(event) => { update({ topK: event.target.value, submitted: undefined, expanded: undefined }) }} /></label>
        </div>
        <ScoutingDisclosure label="How to read similarity results" filters={false}>
          <p>Position evidence uses recorded starts. Performance statistics cover the whole club-season. Market values are dated estimates.</p>
        </ScoutingDisclosure>
        {(selectedLeagues.length > 1 || (reference && !selectedLeagues.includes(reference.competition_id))) && <p className="data-note">Pooled comparisons do not adjust for differences in league strength.</p>}
        {reference && reference.minutes < minutes && <p className="inline-error" role="status">The reference profile has fewer minutes than the selected minimum.</p>}
        {dataset.isError && <Status error={dataset.error} retry={() => dataset.refetch()} />}
        {dataset.data && !selectedLeagues.length && <p className="inline-error" role="alert">Select at least one league.</p>}
        {error && <p className="inline-error" role="alert">{error}</p>}
        <button type="submit" className="button primary" disabled={!reference || !currentRole?.template || !selectedLeagues.length || Boolean(error) || !dataset.data || results.isFetching}>
          {results.isFetching ? 'Finding similar players…' : 'Find Similar Players'}
        </button>
      </form>
    </section>
    {!submitted ? <ResultsState empty="Select a reference profile and choose Find Similar Players." />
      : results.isPending || results.isError ? <ResultsState loading={results.isPending} error={results.error} retry={() => results.refetch()} />
      : results.data && <section className="panel intelligence-results">
        <ResultsToolbar title={results.data.recommendations.length + ' recommendations for ' + results.data.reference.player.display_name}>
          <label className="inline-field">Sort attribute<select value={sortGroup} onChange={event => {
            const group = event.target.value as keyof typeof sortGroups
            update({ sort: sortGroups[group][group === 'similarity' || group === 'minutes' ? 1 : 0], offset: 0 })
          }}>{Object.entries(sortNames).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
          <label className="inline-field">Sort order<select value={sort} disabled={sortGroup === 'rank'} onChange={event => update({ sort: event.target.value as Sort, offset: 0 })}>
            {sortGroups[sortGroup].map(key => <option key={key} value={key}>{key === 'rank' ? 'Algorithm rank' : key === 'name' ? 'A–Z'
              : key === 'name_desc' ? 'Z–A' : key.endsWith('_asc') ? 'Lowest first' : 'Highest first'}</option>)}</select></label>
        </ResultsToolbar>
        <p className="comparison-context">{rankingLabels[results.data.ranking_mode]} · {results.data.template} · Reference leagues {results.data.leagues.join(', ')} · {results.data.cohort_size} complete reference profiles
          {results.data.valuation_provider && <> · {valuationSourceLabel(results.data.valuation_provider)} as of {dateLabel(results.data.valuation_as_of)}</>}</p>
        <ul className="comparison-warnings">{results.data.warnings.map((item) => <li key={item}>{item}</li>)}</ul>
        {!results.data.recommendations.length ? <ResultsState empty={results.data.empty_reason ??
          'No comparable profiles match your recruitment filters.'} /> : <>
          <PlayerResultsTable label="Similarity recommendations" columns={['Rank','Player','Season','League','Age','Nationality','Position','Minutes','Market estimate','Cosine similarity','Actions']}
            numeric={[0,4,7,8,9]}>
              {page.map(({ record }, index) => {
                const row = record.profile
                const id = row.profile_id
                const open = expanded === id
                const comparison = new URLSearchParams([
                  ['profile_id', String(submitted.profile_id)], ['profile_id', String(id)],
                  ['template', results.data.analysis_role.template ?? ''],
                ])
                return <Fragment key={id}>
                  <tr><td className="numeric">{offset + index + 1}</td><PlayerResultIdentity row={row} /><td>{row.season}</td><td>{row.competition}</td>
                    <td className="numeric">{ageLabel(row, true)}</td><td>{row.player.nationality ?? '—'}</td><td>{record.position_evidence?.primary_position ?? role(record.recorded_positions[0])}
                      {record.role_compatibility.status === 'verified_versatile' && <small className="cell-note">Established alternate family</small>}
                      <small className="cell-note">{record.role_compatibility.evidence?.label} · {record.role_compatibility.status === 'inferred' ? 'Inferred' : 'Verified'}</small>
                    </td><td className="numeric">{number(row.minutes)}</td>
                    <td className="numeric"><EligibleEstimate item={row.eligible_valuation} /></td>
                    <td className="numeric"><span>{record.score.toFixed(3)}</span><div className="similarity-score" aria-hidden="true"><i style={{
                      left: `${record.score < 0 ? 50 + record.score * 50 : 50}%`, width: `${Math.abs(record.score) * 50}%`,
                      background: record.score < 0 ? '#fbbf24' : 'var(--accent)',
                    }} /></div><small className="cell-note">Rank score {record.ranking_score.toFixed(3)}</small>
                      {record.exploratory && <small className="cell-note">Exploratory match</small>}</td>
                    <td><div className="row-actions">
                      <SaveButton playerId={row.player.id} compact confirmPulse />
                      <Link className="button" to={`/compare?${comparison}`} onClick={(event) => {
                        if (!(event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)) state.rememberScroll()
                      }}>Compare</Link>
                      <button className="button" aria-expanded={open} onClick={() => update({ expanded: open ? undefined : id })}>Statistics</button>
                    </div></td>
                  </tr>
                  {open && <tr><td colSpan={11} className="similarity-explanation">
                    {record.exploratory && <p>This alternative meets the role criteria but has a larger statistical gap than a standard match.</p>}
                    <p>{record.role_compatibility.explanation}
                      {record.role_compatibility.evidence?.characteristics.map((trait) => ` · ${trait}`)}</p>
                    <p>{record.feature_coverage} of {results.data.template_features} template features used. Values show reference → candidate.</p>
                    <p>Unweighted cosine {record.score.toFixed(3)} · Weighted style {record.style_similarity.toFixed(3)} · Group agreement {record.performance_similarity.toFixed(3)}
                      {' · '}League match {record.league_compatibility} ({record.league_compatibility ? 'same league' : 'different league'})
                      {' · '}Ranking score {record.ranking_score.toFixed(3)}</p>
                    <p className="data-note">Weights {results.data.ranking_weights.map((weight) => Math.round(100 * weight)).join(' / ')} for weighted style, group agreement and same-league preference.</p>
                    <p className="data-note">{Object.entries(record.group_agreement).map(([name, score]) => `${name} ${score.toFixed(2)}`).join(' · ')}</p>
                    <div className="similarity-explanation-grid"><FeatureList title="Closest statistical features" features={record.similarities} />
                      <FeatureList title="Largest statistical differences" features={record.differences} /></div>
                  </td></tr>}
                </Fragment>
              })}
          </PlayerResultsTable>
          <ResultsPager offset={offset} size={size} count={page.length} total={ordered.length} sizes={[5,10,20,25]}
            onPage={next => update({ offset: next })} onSize={next => update({ pageSize: next, offset: 0 })} />
        </>}
      </section>}
  </div>
}
