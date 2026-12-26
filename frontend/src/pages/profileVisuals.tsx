import { useId, useState } from 'react'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { PositionEvidence, Valuation } from '../api'
import { Status } from '../components/Ui'
import { compactMoney, dateLabel, money, valuationSourceLabel } from '../format'

const positions: Record<string, [string, number, number]> = {
  Goalkeeper: ['GK', 160, 260], Sweeper: ['SW', 160, 227], 'Centre-Back': ['CB', 160, 205],
  'Left-Back': ['LB', 56, 211], 'Right-Back': ['RB', 264, 211],
  'Left Wing-Back': ['LWB', 42, 173], 'Right Wing-Back': ['RWB', 278, 173],
  'Defensive Midfield': ['DM', 160, 174], 'Central Midfield': ['CM', 160, 144],
  'Attacking Midfield': ['AM', 160, 107], 'Left Midfield': ['LM', 54, 129], 'Right Midfield': ['RM', 266, 129],
  'Left Winger': ['LW', 54, 66], 'Right Winger': ['RW', 266, 66],
  'Centre-Forward': ['CF', 160, 39], 'Second Striker': ['SS', 160, 76],
}

const startCount = (count: number) => count + (count === 1 ? ' start' : ' starts')
const startShare = (share: number) => (share * 100).toFixed(1) + '%'

export function PositionPitch({ evidence }: { evidence?: PositionEvidence | null }) {
  const [hovered, setHovered] = useState('')
  const [focused, setFocused] = useState('')
  const description = useId()
  if (!evidence?.total_starts) return <Status empty="Recorded starting positions are unavailable for this club-season profile." />
  const active = hovered || focused
  const label = (entry: PositionEvidence['distribution'][number]) =>
    entry.position + ' · ' + startCount(entry.starts) + ' · ' + startShare(entry.share)
  const highlighted = evidence.distribution.find(item => item.position === active)
  const primary = evidence.distribution.find(item => item.position === evidence.primary_position)
  const additional = evidence.distribution.filter(item => item !== primary)
  const highlightEvents = (position: string) => ({
    onFocus: () => setFocused(position),
    onBlur: () => setFocused(''),
    onPointerEnter: () => setHovered(position),
    onPointerLeave: () => setHovered(''),
  })
  function positionRow(item: PositionEvidence['distribution'][number], isPrimary: boolean) {
    return <li key={item.position} className="profile-start-row" data-primary={isPrimary} data-active={item.position === active}
      tabIndex={0} {...highlightEvents(item.position)}>
      <span className="profile-start-icon" aria-hidden>{positions[item.position]?.[0] ?? '—'}</span>
      <div className="profile-start-caption">
        <strong>{item.position}</strong>
        <small>{startCount(item.starts)} · {isPrimary ? 'Primary position' : item.established ? 'Established experience' : 'Limited evidence'}</small>
      </div>
      <span className="profile-start-share">{startShare(item.share)}</span>
      <div className="profile-start-track" aria-hidden><span style={{ width: item.share * 100 + '%' }} /></div>
    </li>
  }
  return <>
    <p className="data-note" id={description}>{evidence.total_starts} recorded {evidence.total_starts === 1 ? 'start' : 'starts'}. Markers show conventional locations for recorded categories. They do not show player tracking or in-match positions.</p>
    <svg className="profile-pitch" viewBox="0 0 320 288" role="group" aria-label="Recorded starting position categories" aria-describedby={description}>
      <g className="profile-pitch-lines" aria-hidden>
        <rect x="16" y="12" width="288" height="264" rx="2" /><path d="M16 144H304" /><circle cx="160" cy="144" r="25" />
        <path d="M91 12v51h138V12 M91 276v-51h138v51 M128 12v19h64V12 M128 276v-19h64v19" />
      </g>
      {evidence.distribution.map((item, index) => {
        const point = positions[item.position]
        if (!point) return null
        const [code, x, y] = point
        return <g key={item.position} className="profile-pitch-point" data-active={item.position === active} transform={'translate(' + x + ' ' + y + ')'}
          tabIndex={0} role="img" aria-label={label(item)} style={{ animationDelay: index * 45 + 'ms' }}
          {...highlightEvents(item.position)}>
          <title>{label(item)}</title>
          <circle r={12 + 6 * Math.sqrt(item.share)} /><text textAnchor="middle" dominantBaseline="central">{code}</text>
        </g>
      })}
    </svg>
    <p className="profile-pitch-detail" aria-live="polite">{highlighted ? label(highlighted) : evidence.primary_position ? 'Primary · ' + evidence.primary_position : 'Primary starting position unavailable · ' + evidence.confidence}</p>
    {primary && <ul className="profile-starts" aria-label="Primary recorded position">{positionRow(primary, true)}</ul>}
    {additional.length > 0 && <ul className="profile-starts" aria-label={primary ? 'Additional recorded positions' : 'Recorded positions'}>
      {additional.map(item => positionRow(item, false))}
    </ul>}
    <p className="data-note">{evidence.source}. Performance statistics cover the entire club-season profile.</p>
  </>
}

const chronological = (a: Valuation, b: Valuation) => a.observed_on.localeCompare(b.observed_on)

export function ValuationSummary({ observations }: { observations: Valuation[] }) {
  if (!observations.length) return <p className="data-note">No valuation observations are available.</p>
  const latest = [...observations].sort((a, b) => chronological(b, a))[0]
  const peak = [...observations].sort((a, b) => b.amount_eur - a.amount_eur || chronological(b, a))[0]
  return <><dl className="profile-values">
    {([['Latest recorded valuation', latest], ['Highest recorded valuation', peak]] as const).map(([label, item]) =>
      <div key={label}><dt>{label}</dt><dd>{compactMoney(item.amount_eur)}</dd><dd className="data-note">
        {dateLabel(item.observed_on)} · {valuationSourceLabel(item.provider)}</dd></div>)}
  </dl><p className="data-note">Historical market estimates in EUR. Observation dates may fall outside the performance season. Estimates do not represent transfer fees.</p></>
}

export function ProfileValuations({ observations }: { observations: Valuation[] }) {
  const [range, setRange] = useState(0)
  const [source, setSource] = useState('')
  const fill = useId()
  const providers = [...new Set(observations.map(item => item.provider))]
  const provider = providers.includes(source) ? source : providers[0]
  const series = observations.filter(item => item.provider === provider).sort(chronological)
  const latest = series.at(-1)
  if (!latest) return <ValuationSummary observations={observations} />
  const cutoff = new Date(latest.observed_on)
  const month = cutoff.getUTCMonth()
  cutoff.setUTCFullYear(cutoff.getUTCFullYear() - range)
  if (cutoff.getUTCMonth() !== month) cutoff.setUTCDate(0)
  const points = series.map(item => ({ ...item, timestamp: Date.parse(item.observed_on) }))
    .filter(item => !range || item.timestamp >= cutoff.getTime())
  return <>
    <ValuationSummary observations={observations} />
    <div className="profile-value-controls">
      {providers.length > 1 && <label>Chart provider<select value={provider} onChange={event => setSource(event.target.value)}>
        {providers.map(item => <option key={item} value={item}>{valuationSourceLabel(item)}</option>)}</select></label>}
      <div role="group" aria-label="Valuation chart date range">{[1, 3, 5, 0].map(years =>
        <button className="button" key={years} aria-pressed={range === years} type="button" onClick={() => setRange(years)}>{years ? years + 'Y' : 'All'}</button>)}</div>
    </div>
    <p className="data-note">Ranges end on the selected provider’s latest observation, {dateLabel(latest.observed_on)}.</p>
    {points.length < 2 && <p className="data-note">Only one observation falls in this range.</p>}
    <div className="profile-valuation-chart" role="img" aria-label="Historical estimated market value in euros over time. Exact observations appear in the records table.">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={points} margin={{ top: 15, right: 20, bottom: 5, left: 4 }}>
          <defs><linearGradient id={fill} x1="0" x2="0" y1="0" y2="1"><stop stopColor="#5DF0A8" stopOpacity={.22} /><stop offset="1" stopColor="#5DF0A8" stopOpacity={.025} /></linearGradient></defs>
          <CartesianGrid stroke="#28354c" vertical={false} />
          <XAxis type="number" scale="time" dataKey="timestamp" domain={['dataMin', 'dataMax']}
            ticks={points.length === 1 ? [points[0].timestamp] : undefined}
            tickFormatter={value => dateLabel(new Date(Number(value)).toISOString())} tick={{ fill: '#9aa6c4', fontSize: 11 }} minTickGap={40} />
          <YAxis width={63} tickFormatter={compactMoney} tick={{ fill: '#9aa6c4', fontSize: 11 }} />
          <Tooltip labelFormatter={value => dateLabel(new Date(Number(value)).toISOString())} formatter={value => [money(Number(value)), 'Estimated market value']}
            contentStyle={{ background: '#101830', borderColor: '#364563', color: '#f3f6ff' }} itemStyle={{ color: '#5df0a8' }} />
          <Area type="linear" dataKey="amount_eur" stroke="#5df0a8" strokeWidth={2.5} fill={'url(#' + fill + ')'}
            isAnimationActive={false} dot={points.length === 1 ? { r: 4 } : false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
    <details className="profile-valuation-records">
      <summary>View All Valuation Records <span>({observations.length})</span></summary>
      <div className="table-scroll" role="region" tabIndex={0} aria-label="Historical valuation records">
        <table><thead><tr><th scope="col">Observation date</th><th scope="col">Provider</th><th scope="col">Estimated value</th></tr></thead>
          <tbody>{[...observations].sort((a, b) => chronological(b, a)).map((item, index) => <tr key={index}>
            <td>{dateLabel(item.observed_on)}</td><td>{valuationSourceLabel(item.provider)}<small className="cell-note">{item.release}</small></td>
            <td>{money(item.amount_eur)}</td></tr>)}</tbody>
        </table>
      </div>
    </details>
  </>
}
