import { useQuery } from '@tanstack/react-query'
import { X } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { ComparisonRadar } from '../components/ComparisonRadar'
import { api } from '../api'
import type { ComparisonAnalysis, Performance } from '../api'
import { PlayerSearch } from '../components/PlayerSearch'
import { DatasetBadge, Heading, PlayerName, Status } from '../components/Ui'
import { number, role } from '../format'
import { compatible, useComparison, useDataset } from '../state'

const baseMetrics = [['minutes', 'Minutes played'], ['goals', 'Goals'], ['assists', 'Assists'], ['expected_goals', 'Expected goals'],
  ['goals_per90', 'Goals per 90'], ['assists_per90', 'Assists per 90'], ['expected_goals_per90', 'xG per 90']] as const

function StatisticsTable({ rows, analysis }: { rows: Performance[]; analysis?: ComparisonAnalysis }) {
  const categories = [...new Set(analysis?.metrics.map((item) => item.category))]
  return <section className="panel dashboard-section">
    <div className="panel-heading"><h2>Statistical comparison</h2><DatasetBadge rows={rows} /></div>
    <div className="table-scroll comparison-table" tabIndex={0} role="region" aria-label="Side-by-side performance">
      <table>
        <thead><tr><th scope="col">Metric</th>{rows.map((row) => <th scope="col" key={row.profile_id}>
          <PlayerName row={row} /><small className="cell-note">{row.club} · {row.competition}</small>
        </th>)}</tr></thead>
        <tbody><tr className="metric-category"><th colSpan={rows.length + 1} scope="rowgroup">Playing time and overview</th></tr>
          {baseMetrics.map(([key, label]) => <tr key={key}><th scope="row">{label}</th>
            {rows.map((row) => <td key={row.profile_id}>{number(row[key])}</td>)}</tr>)}</tbody>
        {categories.map((category) => <tbody key={category}>
          <tr className="metric-category"><th colSpan={rows.length + 1} scope="rowgroup">{category}</th></tr>
          {analysis?.metrics.filter((item) => item.category === category).map((metric) => {
            const scores = metric.values.flatMap((item) => item.percentile === null ? [] : [item.percentile])
            const distinct = new Set(scores).size > 1
            return <tr key={metric.id}><th scope="row" title={metric.description}>{metric.name}<small className="cell-note">{metric.unit}</small></th>
              {metric.values.map((item, index) => <td key={rows[index].profile_id}
                className={distinct && item.percentile === Math.max(...scores) ? 'stronger-metric' : undefined}>
                {number(item.value)}{item.value !== null && metric.unit === '%' ? '%' : ''}
                {(item.total !== null || item.percentile !== null) && <small className="cell-note">
                  {[item.total === null ? null : number(item.total) + ' total',
                    item.percentile === null ? null : number(item.percentile) + 'th percentile'].filter(Boolean).join(' · ')}
                </small>}
              </td>)}
            </tr>
          })}
        </tbody>)}
      </table>
    </div>
  </section>
}

function AnalysisPanel({ rows, initialTemplate }: { rows: Performance[]; initialTemplate?: string }) {
  const [manual, setManual] = useState('')
  const [scope, setScope] = useState<string>()
  const [threshold, setThreshold] = useState<number>()
  const dataset = useDataset()
  const defaults: Record<string, string> = { forward: 'st', midfielder: 'cm', defender: 'cb', goalkeeper: 'gk' }
  const sameRole = rows.every((row) => row.position === rows[0].position)
  const requested = dataset.data?.comparison_templates.some((item) => item.id === initialTemplate) ? initialTemplate : ''
  const template = manual || requested || (sameRole ? defaults[rows[0].position] ?? '' : '')
  const leagues = [...new Map(rows.map((row) => [row.competition_id, row.competition])).entries()]
  const selectedScope = scope === 'pooled' || leagues.some(([id]) => String(id) === scope)
    ? scope : leagues.length === 1 ? String(leagues[0][0]) : 'pooled'
  const league = selectedScope === 'pooled' ? null : Number(selectedScope)
  const minutes = threshold ?? dataset.data?.comparison_min_minutes ?? 900
  const ids = rows.map((row) => row.profile_id)
  const analysis = useQuery({
    queryKey: ['comparison-metrics', ids, template, league, minutes],
    enabled: Boolean(template && dataset.data),
    queryFn: ({ signal }) => api.compareMetrics(ids, template, league, minutes, signal),
  })
  const data = analysis.data
  return <>
    <section className="panel dashboard-section">
      <div className="panel-heading"><h2>Performance percentiles</h2></div>
      <div className="filter-grid comparison-controls">
        <label>Comparison template<select value={template} onChange={(event) => setManual(event.target.value)}>
          <option value="">Choose a common template</option>
          {dataset.data?.comparison_templates.map((item) => <option value={item.id} key={item.id}>{item.name}</option>)}
        </select></label>
        <label>Reference league scope<select value={selectedScope} onChange={(event) => setScope(event.target.value)}>
          {leagues.map(([id, name]) => <option key={id} value={String(id)}>{name}</option>)}
          <option value="pooled">Pool available leagues</option>
        </select></label>
        <label>Minimum reference minutes<select value={minutes} onChange={(event) => setThreshold(Number(event.target.value))}>
          {[450, 900, 1200, 1800].map((value) => <option key={value} value={value}>{value}</option>)}
        </select></label>
      </div>
      <p className="comparison-context">Templates use the source’s broad roles. Detailed player positions require your judgement.</p>
      {dataset.isError ? <Status error={dataset.error} retry={() => dataset.refetch()} /> : dataset.isPending ? <Status loading />
        : !template ? <Status empty="Choose an explicit common template to benchmark profiles from different or unknown roles." />
        : analysis.isPending || analysis.isError ? <Status loading={analysis.isPending} error={analysis.error} retry={() => analysis.refetch()} />
        : data && <>
          <p className="comparison-context"><strong>{number(data.reference_count)} reference profiles</strong> · {data.season} · {role(data.position)} · {data.provider} · {data.minimum_minutes}+ minutes</p>
          <p className="comparison-context">{data.competitions.join(' · ') || 'No eligible league profiles'}.
            Higher volume may reflect a player’s role or team style. Each axis uses its available observations.</p>
          {data.warnings.length > 0 && <ul className="comparison-warnings">{data.warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul>}
          <ComparisonRadar rows={rows} analysis={data} />
        </>}
    </section>
    <StatisticsTable rows={rows} analysis={data} />
  </>
}

export function ComparisonPage() {
  const { selected, toggle, clear, replace, issue } = useComparison()
  const [params, setParams] = useSearchParams()
  const [urlIssue, setUrlIssue] = useState('')
  const linked = params.getAll('profile_id')
  const hasLink = linked.length > 0
  const ids = hasLink ? linked.map(Number) : selected.map((row) => row.profile_id)
  const result = useQuery({ queryKey: ['comparison', ids], enabled: ids.length >= 2, queryFn: ({ signal }) => api.compare(ids, signal) })
  const displayed = hasLink ? result.data ?? [] : selected
  function changeSelection(row: Performance) {
    if (!hasLink) { toggle(row); return }
    const exists = ids.includes(row.profile_id)
    setUrlIssue('')
    if (!exists && (ids.length >= 3 || !displayed.length || !compatible(displayed[0], row))) {
      setUrlIssue('Choose up to three profiles from the same season and performance provider.')
      return
    }
    const next = exists ? displayed.filter((item) => item.profile_id !== row.profile_id) : [...displayed, row]
    if (next.length < 2) {
      replace(next); setParams({}); return
    }
    const query = new URLSearchParams(params)
    query.delete('profile_id')
    next.forEach((item) => query.append('profile_id', String(item.profile_id)))
    setParams(query)
  }
  return <>
    <Heading title="Player comparison" description="Compare two or three club-season profiles from the same season and provider."
      action={ids.length > 0 && <button className="button" onClick={() => { clear(); setParams({}); setUrlIssue('') }}>Clear selection</button>} />
    <section className="panel comparison-picker">
      <PlayerSearch label="Find a profile to compare" onSelect={(row) => {
        if (!ids.includes(row.profile_id)) changeSelection(row)
      }} />
      <span className="muted">{ids.length} of 3 selected</span>
      <div className="selection-list">{displayed.map((row) => <div className="selection" key={row.profile_id}>
        <div><PlayerName row={row} /><small>{row.club} · {row.season} · #{row.profile_id}</small></div>
        <button className="icon-button" aria-label={`Remove profile ${row.profile_id}`} onClick={() => changeSelection(row)}><X size={16} aria-hidden /></button>
      </div>)}</div>
    </section>
    {(hasLink ? urlIssue : issue) && <p className="inline-error" role="alert">{hasLink ? urlIssue : issue}</p>}
    {ids.length < 2 ? <Status empty="Select at least two profiles to compare." />
      : result.isPending || result.isError ? <Status loading={result.isPending} error={result.error} retry={() => result.refetch()} />
      : <AnalysisPanel key={params.get('template') ?? ''} rows={result.data} initialTemplate={params.get('template') ?? undefined} />}
  </>
}
