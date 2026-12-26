import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, Radar } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { Link, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { ComparisonRadar } from '../components/ComparisonRadar'
import { CompareButton, DatasetBadge, SaveButton, Status } from '../components/Ui'
import { ageLabel, compactMoney, dateLabel, number, role } from '../format'
import { historyQuery, profileQuery, useDataset } from '../state'
import { api } from '../api'
import type { ComparisonAnalysis, MetricValue, Performance } from '../api'
import { PositionPitch, ProfileValuations, ValuationSummary } from './profileVisuals'
import './profile.css'

const tabs = { overview: 'Overview', stats: 'Detailed Statistics', valuation: 'Valuation History' } as const
type Tab = keyof typeof tabs
const tabOrder = Object.keys(tabs) as Tab[]
const origins: Record<string, string> = {
  '/players': 'Player Explorer', '/compare': 'Player Comparison', '/similarity': 'Player Similarity',
  '/market': 'Market Intelligence', '/recruitment': 'Recruitment Intelligence', '/assistant': 'Recruitment Assistant',
  '/shortlist': 'Shortlist', '/dashboard': 'Dashboard',
}

function AnimatedStat({ value }: { value: number | null }) {
  const [shown, setShown] = useState(value)
  useEffect(() => {
    if (value === null || value === 0 || matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const start = performance.now()
    let frame: number
    const tick = (now: number) => {
      const progress = Math.min(1, (now - start) / 350)
      const eased = 1 - (1 - progress) ** 3
      setShown(Number.isInteger(value) ? Math.round(value * eased) : value * eased)
      if (progress < 1) frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [value])
  return <strong aria-label={value === null ? 'Unavailable' : number(value)}><span aria-hidden>{number(shown)}</span></strong>
}

function StatCards({ metrics }: { metrics: MetricValue[] }) {
  return <div className="profile-cards">{metrics.map(({ id, name, value, unit, total }) =>
    <div className="panel profile-card" key={id}><small>{name}</small><AnimatedStat value={total ?? value} />
      <span>{total !== null && unit === 'per 90' ? (value === null ? '' : number(value) + ' per 90') : value === null ? 'Unavailable' : unit}</span>
    </div>)}</div>
}

function Statistics({ metrics, analysis }: { metrics: MetricValue[]; analysis?: ComparisonAnalysis }) {
  const byMetric = new Map(analysis?.metrics.map(metric => [metric.id, metric.values[0]?.percentile]))
  return <div className="profile-stat-groups">{[...new Set(metrics.map(item => item.category))].map(category => {
    const group = metrics.filter(item => item.category === category)
    const totals = group.some(item => item.total !== null)
    const percentiles = group.some(item => byMetric.get(item.id) != null)
    return <section className="panel profile-section" key={category}>
      <h2>{category}</h2>
      <div className="table-scroll" role="region" aria-label={category} tabIndex={0}>
        <table><thead><tr><th scope="col">Metric</th><th scope="col">Value</th>{totals && <th scope="col">Season total</th>}{percentiles && <th scope="col">Percentile</th>}</tr></thead>
          <tbody>{group.map(item => <tr key={item.id}><th scope="row">{item.name}
            <details className="profile-metric-note"><summary>Definition</summary>{item.description}</details></th>
            <td>{number(item.value)}{item.value !== null && <small className="cell-note">{item.unit}</small>}</td>
            {totals && <td>{number(item.total)}</td>}{percentiles && <td>{number(byMetric.get(item.id) ?? null)}</td>}
          </tr>)}</tbody>
        </table>
      </div>
    </section>
  })}</div>
}

function useProfilePosition(profileId?: number) {
  return useQuery({ queryKey: ['similarity-role', 'lineup-positions', profileId], enabled: Boolean(profileId),
    queryFn: ({ signal }) => api.similarityRole(profileId!, signal) })
}

function PerformanceView({ row, observations, tab, selectTab, position, controls, valuation, historyPanel }: {
  row: Performance; observations: MetricValue[]; tab: Tab; selectTab: (tab: Tab) => void
  position: ReturnType<typeof useProfilePosition>; controls: ReactNode; valuation: ReactNode; historyPanel: ReactNode
}) {
  const dataset = useDataset()
  const [choice, setChoice] = useState('')
  const evidence = position.data?.position_evidence
  const supported = dataset.data?.comparison_templates.filter(item =>
    position.data?.roles.some(candidate => candidate.template === item.id)) ?? []
  const template = supported.find(item => item.id === choice) ?? supported.find(item => item.id === position.data?.template) ?? supported[0]
  const minutes = dataset.data?.comparison_min_minutes
  const ids = [row.profile_id]
  const analysis = useQuery({
    queryKey: ['comparison-metrics', ids, template?.id, row.competition_id, minutes],
    enabled: Boolean(template && minutes),
    queryFn: ({ signal }) => api.compareMetrics(ids, template!.id, row.competition_id, minutes!, signal),
  })
  const overview: MetricValue[] = [
    { id: 'minutes', name: 'Minutes played', value: row.minutes, unit: 'minutes', total: null },
    { id: 'goals', name: 'Goals', value: row.goals_per90, total: row.goals, unit: 'per 90' },
    { id: 'assists', name: 'Assists', value: row.assists_per90, total: row.assists, unit: 'per 90' },
    { id: 'expected_goals', name: 'Expected goals', value: row.expected_goals_per90, total: row.expected_goals, unit: 'per 90' },
  ].map(item => ({ ...item, category: 'Playing time and overview', description: item.name + ' for this club-season profile.', percentile: null }))
  const byId = new Map(observations.map(item => [item.id, item]))
  const keeper = ['save_pct', 'conceded', 'psxg'].flatMap(id => byId.get(id) ?? [])
  const selectedMetrics = analysis.data?.metrics.flatMap(item => item.values[0]?.value != null ? [item.values[0]] : []).slice(0, 6) ?? []
  return <>
    <StatCards metrics={row.position === 'goalkeeper' ? [overview[0], ...keeper] : overview} />
    {controls}
    <section className="profile-tab-slot" role="tabpanel" id={'profile-panel-' + tab} aria-labelledby={'profile-tab-' + tab} tabIndex={0}>
    {tab === 'overview' && <div key="overview" className="profile-reveal">
      <div className="profile-analysis-grid">
        <section className="panel profile-section profile-radar">
          <h2>Performance radar</h2>
          {position.isPending || dataset.isPending ? <div className="profile-skeleton profile-chart-skeleton" role="status" aria-label="Loading radar" />
            : position.isError || dataset.isError ? <Status error={position.error ?? dataset.error} retry={() => position.isError ? position.refetch() : dataset.refetch()} />
            : !template ? <Status empty="The available position evidence does not support a radar template." /> : <>
              <label className="profile-template">Analysis template<select value={template.id} onChange={event => setChoice(event.target.value)}>
                {supported.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
              </select></label>
              <p className="data-note">{position.data?.roles.find(item => item.template === template.id)?.explanation ?? position.data?.explanation}</p>
              {analysis.isPending ? <div className="profile-skeleton profile-chart-skeleton" role="status" aria-label="Loading percentiles" />
                : analysis.isError ? <Status error={analysis.error} retry={() => analysis.refetch()} />
                : analysis.data && <>
                  <p className="data-note">{analysis.data.reference_count} {role(analysis.data.position).toLowerCase()} profiles · {row.competition} · {row.season} · {analysis.data.minimum_minutes}+ minutes. Percentiles describe performance within this cohort.</p>
                  <ComparisonRadar key={template.id} rows={[row]} analysis={analysis.data} showMetricContext />
                  {analysis.data.warnings.map(warning => <p key={warning} className="data-note">{warning}</p>)}
                </>}
            </>}
        </section>
        <section className="panel profile-section">
          <h2>Recorded starting positions</h2>
          {position.isPending ? <div className="profile-skeleton profile-chart-skeleton" role="status" aria-label="Loading recorded positions" />
            : position.isError ? <Status error={position.error} retry={() => position.refetch()} />
            : <PositionPitch evidence={evidence} />}
        </section>
      </div>
      <section className="panel profile-section">
        <div className="panel-heading"><h2>Selected performance metrics</h2><button className="button" onClick={() => selectTab('stats')}>View Detailed Statistics</button></div>
        {selectedMetrics.length ? <dl className="profile-key-metrics">{selectedMetrics.map(item => <div key={item.id}><dt>{item.name}</dt>
          <dd>{number(item.value)} <small>{item.unit}</small></dd></div>)}</dl> : <p className="data-note">Position-specific overview metrics are currently unavailable.</p>}
      </section>
      {valuation}
    </div>}
    {tab === 'stats' && <div key="stats" className="profile-reveal"><Statistics metrics={[...overview, ...observations]} analysis={analysis.data} /></div>}
    {tab === 'valuation' && historyPanel}
    </section>
  </>
}

export function ProfilePage() {
  const { id } = useParams()
  const playerId = Number(id)
  const location = useLocation()
  const navigate = useNavigate()
  const tabButtons = useRef<(HTMLButtonElement | null)[]>([])
  const [params, setParams] = useSearchParams()
  const tabParam = params.get('tab') ?? ''
  const tab = Object.hasOwn(tabs, tabParam) ? tabParam as Tab : 'overview'
  const selectTab = (next: Tab) => setParams(previous => {
    const updated = new URLSearchParams(previous)
    if (next === 'overview') updated.delete('tab')
    else updated.set('tab', next)
    return updated
  }, { replace: true, state: location.state })
  const validId = Number.isInteger(playerId) && playerId > 0 && playerId <= 2147483647
  const profile = useQuery({ ...profileQuery(playerId), enabled: validId })
  const history = useQuery({ ...historyQuery(playerId), enabled: Boolean(profile.data) })
  const selected = profile.data?.performances.find(row => row.profile_id === Number(params.get('profile')))
  const row = selected ?? profile.data?.performances[0]
  const position = useProfilePosition(row?.profile_id)
  const previousPath = location.state?.profileOrigin
  const origin = typeof previousPath === 'string' && Object.hasOwn(origins, previousPath) ? previousPath : '/players'
  const canReturn = origin === previousPath
  if (!validId) return <Status empty="Player not found." />
  if (!profile.data) return profile.isPending ? <div className="profile-page" role="status" aria-label="Loading player profile">
    <div className="profile-skeleton profile-header-skeleton" /><div className="profile-cards">{[1, 2, 3, 4].map(key => <div key={key} className="profile-skeleton profile-card" />)}</div>
    <div className="profile-analysis-grid"><div className="profile-skeleton profile-chart-skeleton" /><div className="profile-skeleton profile-chart-skeleton" /></div>
  </div> : <Status error={profile.error} retry={() => profile.refetch()} />
  const { player, performances } = profile.data
  const records = history.data?.observations ?? []
  const latest = records.reduce<(typeof records)[number] | undefined>((current, item) =>
    !current || item.observed_on > current.observed_on ? item : current, undefined)
  const historyStatus = history.isPending ? <div className="profile-skeleton profile-chart-skeleton" role="status" aria-label="Loading valuations" />
    : history.isError ? <Status error={history.error} retry={() => history.refetch()} /> : null
  const summary = <section className="panel profile-section">
    <div className="panel-heading"><h2>Market valuation</h2><button className="button" onClick={() => selectTab('valuation')}>View Valuation History</button></div>
    {historyStatus ?? <ValuationSummary observations={records} />}
  </section>
  const historyPanel = <section className="panel profile-section profile-reveal">
    <h2>Valuation history</h2>{historyStatus ?? <ProfileValuations key={playerId} observations={records} />}
  </section>
  const controls = <div className="profile-tabs" role="tablist" aria-label="Player analysis">
    <div className="profile-tab-indicator" aria-hidden style={{ transform: 'translateX(' + 100 * tabOrder.indexOf(tab) + '%)' }} />
    {tabOrder.map((name, index) => <button key={name} ref={element => { tabButtons.current[index] = element }}
      type="button" id={'profile-tab-' + name} role="tab" aria-selected={tab === name} aria-controls={'profile-panel-' + name}
      tabIndex={tab === name ? 0 : -1} onClick={() => selectTab(name)} onKeyDown={event => {
        const next = { ArrowRight: (index + 1) % 3, ArrowLeft: (index + 2) % 3, Home: 0, End: 2 }[event.key]
        if (next === undefined) return
        event.preventDefault()
        selectTab(tabOrder[next])
        tabButtons.current[next]?.focus()
      }}>{tabs[name]}</button>)}
  </div>
  return <div className="profile-page">
    <Link className="inline-link back-link" to={origin} onClick={event => {
      if (canReturn && event.button === 0 && !event.metaKey && !event.ctrlKey && !event.shiftKey && !event.altKey) {
        event.preventDefault()
        navigate(-1)
      }
    }}><ArrowLeft size={16} aria-hidden /> Back to {origins[origin]}</Link>
    <header className="panel profile-identity">
      <small className="profile-eyebrow">Player intelligence</small>
      <h1>{player.display_name}</h1>
      {row && <p>{row.club} · {row.competition} · {row.season}</p>}
      <dl className="profile-identity-fields">
        <div><dt>Nationality</dt><dd>{player.nationality ?? 'Unavailable'}</dd></div>
        {row && <><div><dt>Age at season end</dt><dd>{ageLabel(row)}</dd></div><div><dt>Broad position</dt><dd>{role(row.position)}</dd></div>
          <div><dt>Primary recorded starting position</dt><dd>{position.isPending ? 'Loading…' : position.data?.position_evidence?.primary_position ?? 'Unavailable'}</dd></div></>}
        <div><dt>Birth year</dt><dd>{player.birth_year ?? 'Unavailable'}</dd></div>
        <div><dt>Latest recorded valuation</dt><dd>{latest ? compactMoney(latest.amount_eur) + ' · ' + dateLabel(latest.observed_on) : history.isPending ? 'Loading…' : 'Unavailable'}</dd></div>
      </dl>
      {row && <div className="profile-source"><label>Season and club profile<select value={row.profile_id} onChange={event => {
        const updated = new URLSearchParams(params)
        updated.set('profile', event.target.value)
        setParams(updated, { replace: true, state: location.state })
      }}>{performances.map(item => <option key={item.profile_id} value={item.profile_id}>
        {item.season} · {item.club} · {item.competition} · {item.provider}</option>)}</select></label>
        <DatasetBadge rows={[row]} /><small className="data-note">{row.provider} · {row.release}</small></div>}
      <div className="profile-actions"><SaveButton playerId={playerId} confirmPulse />
        {row && <><CompareButton row={row} /><Link className="button" to="/similarity" state={{ similarityReference: row }}><Radar size={16} aria-hidden /> Find Similar Players</Link></>}
      </div>
    </header>
    {params.has('profile') && !selected && <p className="data-note" role="status">That performance profile is unavailable. Showing another profile for this player.</p>}
    {row ? <PerformanceView key={row.profile_id} row={row} observations={profile.data.profile_metrics[row.profile_id] ?? []}
      tab={tab} selectTab={selectTab} position={position} controls={controls} valuation={summary} historyPanel={historyPanel} />
      : <><Status empty="No performance profiles are available for this player." />{historyPanel}</>}
  </div>
}
