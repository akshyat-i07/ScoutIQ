import { Eye, EyeOff } from 'lucide-react'
import type { CSSProperties } from 'react'

interface LegendEntry {
  id: number
  name: string
  club: string
  color: string
  detail?: string
}

export function ChartLegend({ label, entries, hidden = [], onToggle }: {
  label: string
  entries: LegendEntry[]
  hidden?: number[]
  onToggle?: (id: number) => void
}) {
  return <ul className="scout-chart-legend" aria-label={label}>
    {entries.map(entry => {
      const visible = !hidden.includes(entry.id)
      const contents = <>
        <span className="scout-chart-legend-dot" aria-hidden />
        <span className="scout-chart-legend-text">
          <strong>{entry.name}</strong>
          <small>{entry.club}</small>
          {entry.detail && <small>{entry.detail}</small>}
        </span>
      </>
      return <li key={entry.id} style={{ '--legend-color': entry.color } as CSSProperties}>
        {onToggle ? <button type="button" className="scout-chart-legend-entry" aria-pressed={visible}
          aria-label={'Show ' + entry.name + ', ' + entry.club} onClick={() => onToggle(entry.id)}>
          {contents}
          {visible ? <Eye size={16} aria-hidden /> : <EyeOff size={16} aria-hidden />}
        </button> : <div className="scout-chart-legend-entry">{contents}</div>}
      </li>
    })}
  </ul>
}
