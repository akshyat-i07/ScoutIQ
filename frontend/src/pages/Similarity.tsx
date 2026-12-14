import { useQuery } from '@tanstack/react-query'
import { Fragment, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api'
import type { FeatureDifference, SimilarityRanking } from '../api'
import { PlayerSearch } from '../components/PlayerSearch'
import { Heading, PlayerName, SaveButton, Status } from '../components/Ui'
import { EligibleEstimate } from '../components/Valuation'
import { ageLabel, dateLabel, number, role, valuationSourceLabel } from '../format'
import { validCutoff } from '../search'
import { useDataset } from '../state'
import { ageFilters, eurosFromMillions, scoutFilters } from './explorerFilters'
import type { Draft } from './explorerFilters'
import { similarityCache, similaritySorts as sorts, useSimilarityScroll, useSimilaritySession } from './similaritySession'

type Sort = keyof typeof sorts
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
  const { session, update, clear } = state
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
        minutes: () => second.minutes - first.minutes,
        name: () => alphabetical.compare(first.player.display_name, second.player.display_name),
      }
      return comparisons[sort]() || a.originalRank - b.originalRank
    })

  return <>
    <Heading title="Player similarity" description="Find historical club-season profiles with similar observed statistics." action={<button className="button" onClick={() => {
      clear()
      setSearchKey((key) => key + 1)
    }}>Clear All</button>} />
    <section className="panel">
      <div className="panel-heading"><h2>Reference and recruitment filters</h2></div>
      <form className="budget-form" onSubmit={(event) => {
        event.preventDefault()
        if (!reference || !currentRole?.template || !selectedLeagues.length || error || !validCutoff(cutoff) || !dataset.data) return
        const parameters = { ...checked.filters, profile_id: reference.profile_id, template: analysisPosition,
          competition_ids: [...selectedLeagues].sort((a, b) => a - b), min_minutes: minutes,
          top_k: limit, min_value_eur: low.euros, max_value_eur: high.euros, valuation_as_of: cutoff, ranking_mode: rankingMode }
        if (JSON.stringify(parameters) === JSON.stringify(submitted)) void results.refetch()
        update({ submitted: parameters, expanded: undefined })
      }}>
        <PlayerSearch key={searchKey} label="Find a reference player" onSelect={(row) => {
          const { profile_id, club, competition, competition_id, season, minutes, player } = row
          update({ reference: { profile_id, club, competition, competition_id, season, minutes,
            player: { id: player.id, display_name: player.display_name } }, analysisPosition: undefined, submitted: undefined, expanded: undefined })
        }} />
        {reference && <p className="data-note"><Link className="player-link" to={`/players/${reference.player.id}?profile=${reference.profile_id}`}>{reference.player.display_name}</Link> · {reference.club} · {reference.competition} · {reference.season} · {number(reference.minutes)} minutes</p>}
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
        <div className="filter-grid similarity-filters">
          {(currentRole?.position_evidence && Object.keys(currentRole.position_evidence.families).length > 1 ||
            analysisPosition) && <label>Analysis position<select value={analysisPosition ?? ''} onChange={(event) => {
              const template = event.target.value || undefined
              update({ analysisPosition: template, submitted: submitted ? { ...submitted, template } : undefined,
                expanded: undefined })
            }}>
            <option value="">Automatic</option>
            {currentRole?.roles.filter((item) => currentRole.position_evidence?.families[item.template]).map((item) => {
              const evidence = currentRole.position_evidence!
              const starts = evidence.families[item.template]
              return <option key={item.template} value={item.template}>{item.label} · {starts} starts ({(100 * starts / evidence.total_starts).toFixed(1)}%)</option>
            })}
          </select></label>}
          <details className="league-picker">
            <summary>Leagues <span className="cell-note">{allSelected ? 'All leagues' : `${selectedLeagues.length} selected`}</span></summary>
            <fieldset aria-label="Leagues">
              <label><input type="checkbox" checked={allSelected} disabled={!leagues.length}
                onChange={() => chooseLeagues(allSelected ? [] : leagues.map(([id]) => id))} /> All leagues</label>
              {leagues.map(([id, name]) => <label key={id}>
                <input type="checkbox" checked={selectedLeagues.includes(id)}
                  onChange={() => chooseLeagues(selectedLeagues.includes(id)
                    ? selectedLeagues.filter((item) => item !== id) : [...selectedLeagues, id])} /> {name}
              </label>)}
            </fieldset>
          </details>
          <label>Club<select value={draft.club_id ?? ''} onChange={(event) => setField('club_id', event.target.value)}>
            <option value="">All clubs</option>{clubs
              .map((club) => <option key={club.id} value={club.id}>{club.name}</option>)}
          </select></label>
          {ageFilters.map(([key, label]) => <label key={key}>{label}<input inputMode="numeric" value={draft[key] ?? ''}
            onChange={(event) => setField(key, event.target.value)} /></label>)}
          {(['minimum', 'maximum'] as const).map((key) => <label key={key}>{key === 'minimum' ? 'Minimum' : 'Maximum'} market value (€M)
            <input inputMode="decimal" value={budgets[key]} onChange={(event) => {
              update({ budgets: { ...budgets, [key]: event.target.value }, submitted: undefined, expanded: undefined })
            }} /></label>)}
          <label>Minimum minutes<input type="number" min="1" max="5000" value={minimumMinutes}
            onChange={(event) => { update({ minimumMinutes: event.target.value, submitted: undefined, expanded: undefined }) }} /></label>
          <label>Valuation as of<input type="date" min="1800-01-01" value={cutoff} onChange={(event) => setField('valuation_as_of', event.target.value)} /></label>
          <label>Recommendations<input type="number" min="1" max="25" value={topK}
            onChange={(event) => { update({ topK: event.target.value, submitted: undefined, expanded: undefined }) }} /></label>
          <label>Ranking mode<select value={rankingMode} onChange={(event) => {
            const mode = event.target.value as SimilarityRanking
            update({ rankingMode: mode, sort: 'rank', expanded: undefined,
              submitted: submitted ? { ...submitted, ranking_mode: mode } : undefined })
          }}>{Object.entries(rankingLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
        </div>
        <p className="data-note">Position evidence uses recorded starts. Performance statistics cover the whole club-season. Market values are dated estimates.</p>
        {(selectedLeagues.length > 1 || (reference && !selectedLeagues.includes(reference.competition_id))) && <p className="data-note">Pooled comparisons do not adjust for differences in league strength.</p>}
        {reference && reference.minutes < minutes && <p className="inline-error" role="status">The reference profile has fewer minutes than the selected minimum.</p>}
        {dataset.isError && <Status error={dataset.error} retry={() => dataset.refetch()} />}
        {dataset.data && !selectedLeagues.length && <p className="inline-error" role="alert">Select at least one league.</p>}
        {error && <p className="inline-error" role="alert">{error}</p>}
        <button type="submit" className="button primary" disabled={!reference || !currentRole?.template || !selectedLeagues.length || Boolean(error) || !dataset.data || results.isFetching}>
          Find Similar Players
        </button>
      </form>
    </section>
    {!submitted ? <Status empty="Select a reference profile and choose Find Similar Players." />
      : results.isPending || results.isError ? <Status loading={results.isPending} error={results.error} retry={() => results.refetch()} />
      : results.data && <section className="panel dashboard-section">
        <div className="panel-heading"><h2>Ranked recommendations</h2><span>{results.data.recommendations.length} matches</span>
          <label className="inline-field">Sort by <select value={sort} onChange={(event) => update({ sort: event.target.value as Sort })}>
            {Object.entries(sorts).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          </select></label></div>
        <p className="comparison-context">{rankingLabels[results.data.ranking_mode]} · {results.data.template} · Reference leagues {results.data.leagues.join(', ')} · {results.data.cohort_size} complete reference profiles
          {results.data.valuation_provider && <> · {valuationSourceLabel(results.data.valuation_provider)} as of {dateLabel(results.data.valuation_as_of)}</>}</p>
        <ul className="comparison-warnings">{results.data.warnings.map((item) => <li key={item}>{item}</li>)}</ul>
        {!results.data.recommendations.length ? <Status empty={results.data.empty_reason ??
          'No comparable profiles match your recruitment filters.'} />
          : <div className="table-scroll" role="region" aria-label="Similarity recommendations" tabIndex={0}>
            <table><thead><tr>{['Rank','Player','Club','League','Age','Position','Minutes','Market estimate','Cosine similarity','Actions']
              .map((label) => <th scope="col" key={label}>{label}</th>)}</tr></thead>
              <tbody>{ordered.map(({ record }, index) => {
                const row = record.profile
                const id = row.profile_id
                const open = expanded === id
                const comparison = new URLSearchParams([
                  ['profile_id', String(submitted.profile_id)], ['profile_id', String(id)],
                  ['template', results.data.analysis_role.template ?? ''],
                ])
                return <Fragment key={id}>
                  <tr><td>{index + 1}</td><td><PlayerName row={row} /></td><td>{row.club}</td><td>{row.competition}</td>
                    <td>{ageLabel(row, true)}</td><td>{record.position_evidence?.primary_position ?? role(record.recorded_positions[0])}
                      {record.role_compatibility.status === 'verified_versatile' && <small className="cell-note">Established alternate family</small>}
                      <small className="cell-note">{record.role_compatibility.evidence?.label} · {record.role_compatibility.status === 'inferred' ? 'Inferred' : 'Verified'}</small>
                    </td><td>{number(row.minutes)}</td>
                    <td><EligibleEstimate item={row.eligible_valuation} /></td>
                    <td><span>{record.score.toFixed(3)}</span><div className="similarity-score" aria-hidden="true"><i style={{
                      left: `${record.score < 0 ? 50 + record.score * 50 : 50}%`, width: `${Math.abs(record.score) * 50}%`,
                      background: record.score < 0 ? '#fbbf24' : 'var(--accent)',
                    }} /></div><small className="cell-note">Rank score {record.ranking_score.toFixed(3)}</small>
                      {record.exploratory && <small className="cell-note">Exploratory match</small>}</td>
                    <td><div className="row-actions">
                      <SaveButton playerId={row.player.id} compact />
                      <Link className="button" to={`/compare?${comparison}`} onClick={(event) => {
                        if (!(event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)) state.rememberScroll()
                      }}>Compare</Link>
                      <button className="button" aria-expanded={open} onClick={() => update({ expanded: open ? undefined : id })}>Statistics</button>
                    </div></td>
                  </tr>
                  {open && <tr><td colSpan={10} className="similarity-explanation">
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
              })}</tbody></table>
          </div>}
      </section>}
  </>
}
