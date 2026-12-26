import { useState } from 'react'
import type { CSSProperties } from 'react'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { ComparisonAnalysis, ComparisonMetric, Performance, Valuation } from '../api'
import { PlayerName, Status } from '../components/Ui'
import { ChartLegend } from '../components/ChartLegend'
import { compactMoney, dateLabel, money, number, valuationSourceLabel } from '../format'

interface PlayerSeries { row: Performance; slot: number; color: string }
export interface ComparisonSeries extends PlayerSeries {
  observations: Valuation[]
  chartProvider?: string
  pending: boolean
  error: Error | null
  retry: () => void
}

const baseMetrics = [
  ['minutes', 'Minutes played', 'minutes'], ['goals', 'Goals', 'total'], ['assists', 'Assists', 'total'],
  ['expected_goals', 'Expected goals', 'total'], ['goals_per90', 'Goals', 'per 90'], ['assists_per90', 'Assists', 'per 90'],
  ['expected_goals_per90', 'Expected goals', 'per 90'],
] as const

const playerStyle = (color: string) => ({ '--comparison-player': color } as CSSProperties)

function MetricBar({ value, maximum, color, unit }: { value: number | null; maximum: number | null; color: string; unit: string }) {
  return <div className="head-to-head-value" style={playerStyle(color)}>
    <span>{value === null ? 'Unavailable' : number(value) + (unit === '%' ? '%' : '')}</span>
    {value !== null && maximum !== null && <div className="head-to-head-track" aria-hidden>
      <span style={{ width: (maximum > 0 ? value / maximum * 100 : 0) + '%' }} />
    </div>}
  </div>
}

export function HeadToHead({ series, analysis, onDetails }: { series: PlayerSeries[]; analysis: ComparisonAnalysis; onDetails: () => void }) {
  const metrics = analysis.metrics.filter(metric => metric.values.some(item => item.value !== null))
  const selected = [...metrics.filter(metric => metric.radar), ...metrics.filter(metric => !metric.radar)].slice(0, 8)
  return <section className="panel comparison-section">
    <div className="panel-heading"><h2>Head-to-Head Performance</h2><button className="button" onClick={onDetails}>View Detailed Statistics</button></div>
    <p className="data-note">Bars use raw values and a shared scale within each metric. Percentages use 0–100. Signed measures are shown as numbers.</p>
    {!selected.length ? <Status empty="No observations are available for this template." /> : <>
      {series.length === 2 && <div className="head-to-head-pair-label">{series.map(item =>
        <strong key={item.slot} style={playerStyle(item.color)}>{item.row.player.display_name}</strong>)}</div>}
      <div className="head-to-head-list">{selected.map(metric => {
        const values = metric.values.map(item => item.value)
        const present = values.filter(value => value !== null)
        const signed = ['finishing', 'psxg'].includes(metric.id) || present.some(value => value < 0)
        const maximum = signed ? null : metric.unit === '%' && present.every(value => value <= 100)
          ? 100 : metric.unit === '%' ? null : Math.max(...present)
        const heading = <div className="head-to-head-metric"><strong>{metric.name}</strong><small>{metric.unit}
          {metric.direction === 'lower' && ' · Lower ranks higher'}</small></div>
        return series.length === 2 ? <div className="head-to-head-pair" key={metric.id}>
          <MetricBar value={values[0]} maximum={maximum} color={series[0].color} unit={metric.unit} />
          {heading}
          <MetricBar value={values[1]} maximum={maximum} color={series[1].color} unit={metric.unit} />
        </div> : <div className="head-to-head-triple" key={metric.id}>{heading}
          {series.map((item, index) => <div key={item.slot} style={playerStyle(item.color)}>
            <span>{item.row.player.display_name}</span>
            <MetricBar value={values[index]} maximum={maximum} color={item.color} unit={metric.unit} />
          </div>)}
        </div>
      })}</div>
    </>}
  </section>
}

function MetricRow({ metric }: { metric: ComparisonMetric }) {
  const values = metric.values.flatMap(item => item.value == null ? [] : [item.value])
  const best = metric.direction === 'lower' ? Math.min(...values) : Math.max(...values)
  const comparable = metric.direction !== 'context' && new Set(values).size > 1
  return <tr><th scope="row">{metric.name}<small className="cell-note">{metric.unit}</small>
    <details className="comparison-definition"><summary>Definition</summary>{metric.description}</details></th>
    {metric.values.map((item, index) => <td key={index} className={comparable && item.value === best ? 'stronger-metric' : undefined}>
      {number(item.value)}{item.value !== null && metric.unit === '%' ? '%' : ''}
      {(item.total !== null || item.percentile !== null) && <small className="cell-note">
        {[item.total === null ? null : number(item.total) + ' total',
          item.percentile === null ? null : number(item.percentile) + 'th percentile'].filter(Boolean).join(' · ')}
      </small>}
    </td>)}
  </tr>
}

export function StatisticsTable({ series, analysis }: { series: PlayerSeries[]; analysis?: ComparisonAnalysis }) {
  const [closed, setClosed] = useState<string[]>([])
  const categories = [...new Set(analysis?.metrics.map(item => item.category))]
  const toggle = (category: string) => setClosed(current => current.includes(category)
    ? current.filter(item => item !== category) : [...current, category])
  return <section className="panel comparison-section">
    <h2>Statistical comparison</h2>
    <div className="table-scroll comparison-detail-table" tabIndex={0} role="region" aria-label="Side-by-side performance">
      <table>
        <thead><tr><th scope="col">Metric</th>{series.map(item => <th scope="col" key={item.slot} style={playerStyle(item.color)}>
          <PlayerName row={item.row} /><small className="cell-note">{item.row.club} · {item.row.competition}</small>
        </th>)}</tr></thead>
        {['Playing time and overview', ...categories].map((category, index) => <tbody key={category}>
          <tr className="comparison-stat-category"><th colSpan={series.length + 1} scope="rowgroup">
            <button type="button" aria-expanded={!closed.includes(category)} onClick={() => toggle(category)}>{category}</button>
          </th></tr>
          {!closed.includes(category) && (index === 0 ? baseMetrics.map(([key, label, unit]) => <tr key={key}>
            <th scope="row">{label}<small className="cell-note">{unit}</small></th>
            {series.map(item => <td key={item.slot}>{number(item.row[key])}</td>)}
          </tr>) : analysis?.metrics.filter(item => item.category === category).map(metric => <MetricRow key={metric.id} metric={metric} />))}
        </tbody>)}
      </table>
    </div>
  </section>
}

const byDate = (a: Valuation, b: Valuation) => a.observed_on.localeCompare(b.observed_on)

export function ComparisonMarket({ series, hidden, onToggle, range, onRange }: {
  series: ComparisonSeries[]; hidden: number[]; onToggle: (id: number) => void; range: number; onRange: (range: number) => void
}) {
  const chartSeries = series.map(item => ({ ...item, records: item.observations.filter(value => value.provider === item.chartProvider) }))
  const dates = chartSeries.flatMap(item => item.records.map(value => Date.parse(value.observed_on)))
  const latest = dates.length ? Math.max(...dates) : undefined
  const cutoff = latest === undefined ? undefined : new Date(latest)
  if (range && cutoff) {
    const month = cutoff.getUTCMonth()
    cutoff.setUTCFullYear(cutoff.getUTCFullYear() - range)
    if (cutoff.getUTCMonth() !== month) cutoff.setUTCDate(0)
  }
  const earliest = dates.length ? range ? cutoff!.getTime() : Math.min(...dates) : undefined
  const points = new Map<number, Record<string, number>>()
  for (const item of chartSeries) {
    for (const value of item.records) {
      const timestamp = Date.parse(value.observed_on)
      if (earliest !== undefined && timestamp < earliest) continue
      const point = points.get(timestamp) ?? { timestamp }
      point['slot' + item.slot] = value.amount_eur
      points.set(timestamp, point)
    }
  }
  const plotted = [...points.values()].sort((a, b) => a.timestamp - b.timestamp)
  const available = chartSeries.filter(item => !hidden.includes(item.row.profile_id) && plotted.some(point => Object.hasOwn(point, 'slot' + item.slot)))
  return <section className="panel comparison-section">
    <h2>Market Value</h2>
    <p className="data-note">Historical estimates in EUR. Observation dates may fall outside the performance season. Market estimates do not represent transfer fees.</p>
    <div className="comparison-value-cards">{series.map(item => {
      const latestEstimate = [...item.observations].sort((a, b) => byDate(b, a))[0]
      const peak = [...item.observations].sort((a, b) => b.amount_eur - a.amount_eur || byDate(b, a))[0]
      return <div className="comparison-value-card" key={item.slot} style={playerStyle(item.color)}>
        <h3>{item.row.player.display_name}</h3>
        {item.pending ? <div className="comparison-skeleton" role="status" aria-label="Loading valuation estimates" />
          : item.error ? <Status error={item.error} retry={item.retry} />
          : latestEstimate && peak ? <dl>{([['Latest recorded estimate', latestEstimate], ['Highest recorded estimate', peak]] as const).map(([label, value]) =>
            <div key={label}><dt>{label}</dt><dd>{compactMoney(value.amount_eur)}</dd>
              <dd className="data-note">{dateLabel(value.observed_on)} · {valuationSourceLabel(value.provider)}</dd></div>)}</dl>
            : <p className="data-note">No valuation observations are available.</p>}
      </div>
    })}</div>
    {latest === undefined ? (series.some(item => item.pending) ? <div className="comparison-skeleton comparison-chart-skeleton" role="status" aria-label="Loading valuation chart" />
      : <p className="data-note">No valuation history to chart.</p>) : <>
      <div className="comparison-market-tools">
        <div className="row-actions" role="group" aria-label="Valuation chart date range">{[1, 3, 5, 0].map(years =>
          <button type="button" className="button" key={years} aria-pressed={years === range} onClick={() => onRange(years)}>{years ? years + 'Y' : 'All'}</button>)}</div>
      </div>
      <p className="data-note">Shared window · {dateLabel(new Date(earliest!).toISOString())} to {dateLabel(new Date(latest).toISOString())}. Ends at the latest charted observation across selected players.</p>
      <ChartLegend label="Valuation chart legend" hidden={hidden} onToggle={onToggle}
        entries={chartSeries.filter(item => item.records.length).map(item => ({
          id: item.row.profile_id, name: item.row.player.display_name, club: item.row.club, color: item.color,
          detail: valuationSourceLabel(item.chartProvider!) + (!plotted.some(point => Object.hasOwn(point, 'slot' + item.slot))
            ? ' · No observations in range' : ''),
        }))} />
      {available.length === 0 ? <Status empty="No visible series have recorded estimates in this window." />
        : <div className="comparison-valuation-chart" role="img" aria-label="Historical player market estimates plotted on a shared date and euro axis">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={plotted} margin={{ left: 2, right: 20, top: 12, bottom: 8 }}>
              <CartesianGrid stroke="#28354c" vertical={false} />
              <XAxis dataKey="timestamp" type="number" scale="time" domain={[earliest!, latest]} minTickGap={42}
                ticks={earliest === latest ? [latest] : undefined}
                tickFormatter={value => dateLabel(new Date(Number(value)).toISOString())} tick={{ fill: '#9aa6c4', fontSize: 11 }} />
              <YAxis width={58} tickFormatter={compactMoney} tick={{ fill: '#9aa6c4', fontSize: 11 }} />
              <Tooltip filterNull labelFormatter={value => dateLabel(new Date(Number(value)).toISOString())}
                formatter={(value, name) => [money(Number(value)), name]} contentStyle={{ background: '#101830', borderColor: '#364563' }} />
              {available.map(item => <Line key={item.slot} name={item.row.player.display_name} dataKey={'slot' + item.slot}
                stroke={item.color} strokeWidth={2.5} type="linear" connectNulls isAnimationActive={false}
                dot={{ r: 2.5 }} activeDot={{ r: 5 }} />)}
            </LineChart>
          </ResponsiveContainer>
        </div>}
    </>}
  </section>
}
