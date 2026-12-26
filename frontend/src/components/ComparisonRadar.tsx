import { useState } from 'react'
import { PolarAngleAxis, PolarGrid, PolarRadiusAxis, Radar, RadarChart, ResponsiveContainer } from 'recharts'
import type { ComparisonAnalysis, Performance } from '../api'
import { number } from '../format'
import { ChartLegend } from './ChartLegend'
import { Status } from './Ui'

const colors = ['#4ade80', '#60a5fa', '#fbbf24']

function splitLabel(label: string) {
  if (label.length <= 15 || !label.includes(' ')) return [label]
  const words = label.split(' ')
  const split = words.slice(1).reduce((best, _, index) =>
    Math.abs(words.slice(0, index + 1).join(' ').length - label.length / 2) <
    Math.abs(words.slice(0, best).join(' ').length - label.length / 2) ? index + 1 : best, 1)
  return [words.slice(0, split).join(' '), words.slice(split).join(' ')]
}

export function ComparisonRadar({ rows, analysis, showMetricContext = false, seriesColors, hidden, onToggle }: {
  rows: Performance[]; analysis: ComparisonAnalysis; showMetricContext?: boolean
  seriesColors?: string[]; hidden?: number[]; onToggle?: (id: number) => void
}) {
  const palette = seriesColors ?? (showMetricContext ? ['#5df0a8'] : colors)
  const [activeMetric, setActiveMetric] = useState<string | null>(null)
  const [radius, setRadius] = useState(0)
  const axes = analysis.metrics.filter((metric) => metric.radar)
  if (axes.length < 3) return <Status empty="There are too few comparable metrics for a radar. See the raw statistics below." />
  const active = axes.find((metric) => metric.id === activeMetric)
  const data = axes.map((metric) => ({
    metric: metric.id,
    ...Object.fromEntries(metric.values.map((item, index) => [rows[index].profile_id, item.percentile])),
  }))
  return <>
    <ChartLegend label="Performance radar legend" hidden={hidden} onToggle={onToggle}
      entries={rows.map((row, index) => ({ id: row.profile_id, name: row.player.display_name, club: row.club, color: palette[index] }))} />
    <div className="radar-chart" role="group" aria-label="Player performance percentile radar">
      <ResponsiveContainer width="100%" height="100%"
        onResize={(width, height) => setRadius(Math.max(1, Math.min(246, (width - (width < 480 ? 152 : 190)) / 2, height * .4)))}>
        <RadarChart data={data} outerRadius={radius || '68%'}>
          <PolarGrid stroke="#46515e" gridType="circle" />
          <PolarAngleAxis dataKey="metric" tick={({ x, y, textAnchor, payload }) => {
            const metric = axes.find((axis) => axis.id === payload.value)
            if (!metric) return <text />
            const lines = splitLabel(metric.name)
            return <text x={x} y={y} textAnchor={textAnchor} dominantBaseline="central"
              tabIndex={0} className="radar-axis" aria-label={metric.name}
              onPointerEnter={() => setActiveMetric(metric.id)} onPointerLeave={() => setActiveMetric(null)}
              onFocus={() => setActiveMetric(metric.id)} onBlur={() => setActiveMetric(null)}>
              {lines.map((line, i) => <tspan key={line} x={x} dy={i ? 13 : lines.length > 1 ? -6 : 0}>{line}</tspan>)}
            </text>
          }} />
          <PolarRadiusAxis angle={90 - 180 / axes.length} domain={[0, 100]} ticks={[0, 20, 40, 60, 80, 100]} axisLine={false}
            tick={({ x, y, payload }) => <text x={Number(x) + 5} y={Number(y) - 2} className="radar-percentile">{payload.value || ''}</text>} />
          {rows.map((row, index) => !hidden?.includes(row.profile_id) && <Radar key={row.profile_id} name={row.player.display_name} dataKey={String(row.profile_id)}
            stroke={palette[index]} strokeWidth={2.6} fill={palette[index]} fillOpacity={0.15}
            dot={{ r: 3.5 }} isAnimationActive={false} />)}
        </RadarChart>
      </ResponsiveContainer>
      {active && <div className="radar-tooltip" role="status"><strong>{active.name}</strong>
        {rows.map((row, index) => <div key={row.profile_id}>
          {row.player.display_name} · {number(active.values[index].value)} {active.unit} · {number(active.values[index].percentile)}th percentile
        </div>)}
        <small>{active.reference_count} reference profiles</small>
        {showMetricContext && <small className="cell-note">{analysis.competitions.join(', ')} · {analysis.season} · {analysis.minimum_minutes}+ minutes.
          {active.direction === 'lower' ? ' Lower values rank higher.' : ' Higher values rank higher.'} {active.description}</small>}
      </div>}
    </div>
  </>
}
