import { useQueries, useQuery } from '@tanstack/react-query'
import { Plus, UserPlus } from 'lucide-react'
import { useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import type { ComparisonSlots } from '../state'
import type { Performance } from '../api'
import { ComparisonRadar } from '../components/ComparisonRadar'
import { PlayerSearch } from '../components/PlayerSearch'
import { DatasetBadge, Heading, PlayerName, SaveButton, Status } from '../components/Ui'
import { ageLabel, compactMoney, dateLabel, number, profileLink, role } from '../format'
import { compatible, historyQuery, useComparison, useDataset } from '../state'
import { ComparisonMarket, HeadToHead, StatisticsTable, type ComparisonSeries } from './comparisonPanels'
import './comparison.css'

const palette = ['#5df0a8', '#60a5fa', '#fbbf24']
const tabs = { overview: 'Overview', stats: 'Detailed Statistics', market: 'Market Value' } as const
type Tab = keyof typeof tabs
const tabOrder = Object.keys(tabs) as Tab[]
const defaults: Record<string, string> = { forward: 'st', midfielder: 'cm', defender: 'cb', goalkeeper: 'gk' }

export function ComparisonPage() {
  const { slots, clear, replaceSlots, issue } = useComparison()
  const [params, setParams] = useSearchParams()
  const [selectionIssue, setSelectionIssue] = useState('')
  const [editing, setEditing] = useState<number | null>(null)
  const [thirdOpen, setThirdOpen] = useState(false)
  const tabButtons = useRef<(HTMLButtonElement | null)[]>([])
  const linked = params.getAll('profile_id').map(Number)
  const hasLink = linked.length > 0
  const linkedProfiles = useQuery({ queryKey: ['comparison', linked], enabled: hasLink,
    queryFn: ({ signal }) => api.compare(linked, signal) })
  const current = hasLink ? linkedProfiles.data ?? [] : slots
  const series = current.flatMap((row, slot) => row ? [{ row, slot, color: palette[slot] }] : [])
  const rows = series.map(item => item.row)
  const ids = rows.map(row => row.profile_id)
  const dataset = useDataset()
  const playerIds = [...new Set(rows.map(row => row.player.id))]
  const histories = useQueries({ queries: playerIds.map(id => historyQuery(id)) })
  const providers = dataset.data?.valuation_provider
  const valuations = series.map((item): ComparisonSeries => {
    const query = histories[playerIds.indexOf(item.row.player.id)]
    const observations = query.data?.observations ?? []
    const latest = [...observations].sort((a, b) => b.observed_on.localeCompare(a.observed_on))[0]
    const chartProvider = providers && observations.some(value => value.provider === providers) ? providers : latest?.provider
    return { ...item, observations, chartProvider, pending: query.isPending, error: query.error, retry: () => query.refetch() }
  })
  const validComparison = rows.length >= 2
  const leagues = [...new Map(rows.map(row => [row.competition_id, row.competition]))]
  const fromTemplate = params.get('template')
  const template = dataset.data?.comparison_templates.some(item => item.id === fromTemplate)
    ? fromTemplate! : rows.length && rows.every(row => row.position === rows[0].position) ? defaults[rows[0].position] ?? '' : ''
  const scope = params.get('scope')
  const selectedScope = scope === 'pooled' || leagues.some(([id]) => String(id) === scope)
    ? scope! : leagues.length === 1 ? String(leagues[0][0]) : 'pooled'
  const league = selectedScope === 'pooled' ? null : Number(selectedScope)
  const minimum = dataset.data?.comparison_min_minutes ?? 900
  const minutesParam = Number(params.get('minutes'))
  const minutes = [450, 900, 1200, 1800, minimum].includes(minutesParam) ? minutesParam : minimum
  const analysis = useQuery({
    queryKey: ['comparison-metrics', ids, template, league, minutes],
    enabled: Boolean(validComparison && template && dataset.data),
    queryFn: ({ signal }) => api.compareMetrics(ids, template, league, minutes, signal),
  })
  const requestedTab = params.get('tab') ?? ''
  const tab = Object.hasOwn(tabs, requestedTab) ? requestedTab as Tab : 'overview'
  const radarHidden = params.getAll('radar_hidden').map(Number)
  const marketHidden = params.getAll('market_hidden').map(Number)
  function setSetting(key: string, value: string) {
    setParams(previous => {
      const next = new URLSearchParams(previous)
      if (value) next.set(key, value)
      else next.delete(key)
      return next
    }, { replace: true })
  }
  function toggleSeries(key: string, id: number) {
    const next = new URLSearchParams(params)
    const hidden = next.getAll(key).map(Number)
    next.delete(key)
    hidden.filter(value => value !== id).forEach(value => next.append(key, String(value)))
    if (!hidden.includes(id)) next.append(key, String(id))
    setParams(next, { replace: true })
  }
  function selectTab(next: Tab) { setSetting('tab', next === 'overview' ? '' : next) }
  function setSlot(slot: number, row: Performance | null) {
    const next: ComparisonSlots = [current[0] ?? null, current[1] ?? null, current[2] ?? null]
    if (row && next.some((entry, index) => index !== slot && entry?.profile_id === row.profile_id)) {
      setSelectionIssue('This club-season profile is already selected.')
      return
    }
    if (row && next.some((entry, index) => index !== slot && entry && !compatible(entry, row))) {
      setSelectionIssue('Choose profiles from the same season and performance provider.')
      return
    }
    next[slot] = row
    replaceSlots(next)
    setEditing(null)
    setThirdOpen(false)
    setSelectionIssue('')
    if (hasLink) {
      const nextParams = new URLSearchParams(params)
      nextParams.delete('profile_id')
      setParams(nextParams, { replace: true })
    }
  }
  function clearAll() {
    clear()
    setEditing(null)
    setThirdOpen(false)
    setSelectionIssue('')
    setParams({}, { replace: true })
  }
  const pending = hasLink && linkedProfiles.isPending
  const error = hasLink ? linkedProfiles.error : null
  const compactPair = rows.length === 2 && !thirdOpen
  const nextRequired = rows.length < 2 ? [0, 1, 2].find(slot => !current[slot]) : undefined
  const data = analysis.data
  const config = <section className="panel comparison-section">
    <h2>Analysis settings</h2>
    <div className="filter-grid comparison-controls">
      <label>Comparison template<select value={template} onChange={event => setSetting('template', event.target.value)}>
        {!template && <option value="">Choose a common template</option>}
        {dataset.data?.comparison_templates.map(item => <option value={item.id} key={item.id}>{item.name}</option>)}
      </select></label>
      <label>Reference league scope<select value={selectedScope} onChange={event => setSetting('scope', event.target.value)}>
        {leagues.map(([id, name]) => <option key={id} value={String(id)}>{name}</option>)}
        <option value="pooled">Pool available leagues</option>
      </select></label>
      <label>Minimum reference minutes<select value={minutes} onChange={event => setSetting('minutes', event.target.value)}>
        {[...new Set([450, 900, 1200, 1800, minimum])].sort((a, b) => a - b).map(value => <option key={value} value={value}>{value}</option>)}
      </select></label>
    </div>
    <p className="data-note">Templates use the source’s broad roles. Detailed player positions require your judgement.</p>
    {data && <>
      <p className="data-note"><strong>{number(data.reference_count)} reference profiles</strong> · {data.template} · {data.season} · {role(data.position)} · {data.provider} · {data.minimum_minutes}+ minutes</p>
      <p className="data-note">{data.competitions.join(' · ') || 'No eligible league profiles'}. Each metric uses its available reference observations.</p>
      {data.warnings.length > 0 && <ul className="comparison-warnings">{data.warnings.map(warning => <li key={warning}>{warning}</li>)}</ul>}
    </>}
  </section>
  const analysisStatus = dataset.isError ? <Status error={dataset.error} retry={() => dataset.refetch()} />
    : dataset.isPending || (template && analysis.isPending) ? <div className="comparison-skeleton comparison-chart-skeleton" role="status" aria-label="Loading comparison analysis" />
    : !template ? <Status empty="Choose a common template to benchmark these profiles." />
    : analysis.isError ? <Status error={analysis.error} retry={() => analysis.refetch()} /> : null
  return <div className="comparison-workspace">
    <Heading title="Player Comparison" description="Compare performances. Understand differences. Make informed decisions."
      action={(rows.length > 0 || hasLink) && <button className="button" onClick={clearAll}>Clear All</button>} />
    {pending ? <div className="comparison-slots">{linked.slice(0, 3).map((_, index) => <div key={index} className="comparison-skeleton comparison-card-skeleton" />)}</div>
      : error ? <Status error={error} retry={() => linkedProfiles.refetch()} />
      : <>
        <div className={'comparison-slots' + (compactPair ? ' comparison-pair' : '')}>
          {(compactPair ? series.map(item => item.slot) : [0, 1, 2]).map(slot => {
            const row = current[slot]
            const valuation = valuations.find(item => item.slot === slot)
            const latest = valuation?.observations.reduce<(typeof valuation.observations)[number] | undefined>((last, item) =>
              !last || item.observed_on > last.observed_on ? item : last, undefined)
            return <section key={slot} className="panel comparison-slot" data-occupied={Boolean(row)} data-next={slot === nextRequired}
              style={{ '--comparison-player': palette[slot] } as React.CSSProperties}>
              <div className="comparison-slot-label">Player 0{slot + 1}{slot === 2 && !row && nextRequired !== slot && <small>Optional</small>}</div>
              {row ? <div className="comparison-slot-body" key={row.profile_id}>
                <h2><PlayerName row={row} /></h2>
                <p>{row.club} · {row.competition} · {row.season}</p>
                <div className="comparison-identity-data">
                  <span>{ageLabel(row, true)} · {row.player.nationality ?? 'Nationality unavailable'} · {role(row.position)}</span>
                  <span>{latest ? <>Latest estimate <strong>{compactMoney(latest.amount_eur)}</strong> · {dateLabel(latest.observed_on)}</>
                    : valuation?.pending ? 'Loading valuation…' : 'Market estimate unavailable'}</span>
                </div>
                <div className="comparison-actions">
                  <Link className="button" to={profileLink(row)} state={{ profileOrigin: '/compare' }}>View Player Profile</Link>
                  <SaveButton playerId={row.player.id} compact confirmPulse />
                  <button type="button" className="button" aria-expanded={editing === slot} onClick={() => setEditing(editing === slot ? null : slot)}>
                    {editing === slot ? 'Cancel replacement' : 'Replace Player'}</button>
                  <button type="button" className="button" onClick={() => setSlot(slot, null)}>Remove Player</button>
                </div>
                {editing === slot && <PlayerSearch label={'Find replacement for player 0' + (slot + 1)} onSelect={candidate => setSlot(slot, candidate)} />}
              </div> : <div className="comparison-slot-body">
                <UserPlus size={24} aria-hidden />
                <PlayerSearch label={'Find Player 0' + (slot + 1)} onSelect={candidate => setSlot(slot, candidate)} />
              </div>}
            </section>
          })}
          {compactPair && <span className="comparison-vs" aria-hidden>VS</span>}
        </div>
        {compactPair && <button className="button comparison-third" onClick={() => setThirdOpen(true)}><Plus size={16} aria-hidden /> Add Third Player</button>}
      </>}
    {pending && <div className="comparison-skeleton comparison-chart-skeleton" role="status" aria-label="Loading player profiles" />}
    {(selectionIssue || issue) && <p className="inline-error" role="alert">{selectionIssue || issue}</p>}
    {!pending && !error && !validComparison && <p className="comparison-intro data-note">
      {rows.length === 1 ? 'Select one more profile from the same season and performance provider.' : 'Select at least two club-season profiles from the same season and performance provider.'}
    </p>}
    {validComparison && <>
      <div className="comparison-tabs" role="tablist" aria-label="Comparison analysis">
        <span className="comparison-tab-slider" aria-hidden style={{ transform: 'translateX(' + 100 * tabOrder.indexOf(tab) + '%)' }} />
        {tabOrder.map((name, index) => <button key={name} ref={element => { tabButtons.current[index] = element }}
          role="tab" type="button" id={'comparison-tab-' + name} aria-selected={tab === name} tabIndex={tab === name ? 0 : -1}
          aria-controls="comparison-panel" onClick={() => selectTab(name)} onKeyDown={event => {
            const next = { ArrowRight: (index + 1) % 3, ArrowLeft: (index + 2) % 3, Home: 0, End: 2 }[event.key]
            if (next === undefined) return
            event.preventDefault()
            selectTab(tabOrder[next])
            tabButtons.current[next]?.focus()
          }}>{tabs[name]}</button>)}
      </div>
      <div className="comparison-tab-content" key={tab} role="tabpanel" id="comparison-panel" aria-labelledby={'comparison-tab-' + tab} tabIndex={0}>
        {tab !== 'market' && config}
        {tab === 'overview' && <>
          <section className="panel comparison-section comparison-radar">
            <div className="panel-heading"><h2>Performance radar</h2><DatasetBadge rows={rows} /></div>
            <p className="data-note">Percentiles reflect statistical performance within the selected reference cohort. The radar shows metrics with available percentiles for every selected profile.</p>
            {analysisStatus ?? (data && <ComparisonRadar rows={rows} analysis={data} showMetricContext
              seriesColors={series.map(item => item.color)} hidden={radarHidden} onToggle={id => toggleSeries('radar_hidden', id)} />)}
          </section>
          {data && <HeadToHead series={series} analysis={data} onDetails={() => selectTab('stats')} />}
        </>}
        {tab === 'stats' && <>{analysisStatus}<StatisticsTable series={series} analysis={data} /></>}
        {tab === 'market' && <ComparisonMarket series={valuations} hidden={marketHidden}
          onToggle={id => toggleSeries('market_hidden', id)} range={Number(params.get('range')) || 0}
          onRange={range => setSetting('range', range ? String(range) : '')} />}
      </div>
    </>}
  </div>
}
