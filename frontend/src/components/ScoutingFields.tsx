import { Check, ChevronDown } from 'lucide-react'
import type { ReactNode } from 'react'
import './scoutingFields.css'

export function ScoutingChoiceCard({ name, value, checked, onSelect, icon, title, description }: {
  name: string
  value: string
  checked: boolean
  onSelect: () => void
  icon: ReactNode
  title: string
  description?: string
}) {
  return <label className="scouting-option">
    <input type="radio" className="sr-only" name={name} value={value} checked={checked} onChange={onSelect} />
    <span className="scouting-option-leading" aria-hidden>{icon}</span>
    <strong>{title}</strong>
    <span className="scouting-option-check" aria-hidden>{checked && <Check size={17} />}</span>
    {description && <small>{description}</small>}
  </label>
}

export function ScoutingRange({ label, fields }: {
  label: string
  fields: { label: string; value: string; onChange: (value: string) => void; inputMode?: 'numeric' | 'decimal'; maxLength?: number }[]
}) {
  return <fieldset className="scouting-range">
    <legend>{label}</legend>
    <div className="scouting-range-pair">
      <input aria-label={fields[0].label} placeholder="Min" inputMode={fields[0].inputMode ?? 'numeric'}
        maxLength={fields[0].maxLength} value={fields[0].value} onChange={event => fields[0].onChange(event.target.value)} />
      <span aria-hidden>–</span>
      <input aria-label={fields[1].label} placeholder="Max" inputMode={fields[1].inputMode ?? 'numeric'}
        maxLength={fields[1].maxLength} value={fields[1].value} onChange={event => fields[1].onChange(event.target.value)} />
    </div>
  </fieldset>
}

export function ScoutingSummary({ children }: { children: ReactNode }) {
  return <summary className="scouting-summary"><span>{children}</span><ChevronDown size={16} aria-hidden /></summary>
}

export function ScoutingDisclosure({ label, children, filters = true }: {
  label: string; children: ReactNode; filters?: boolean
}) {
  return <details className={filters ? 'scouting-disclosure' : 'scouting-information'}>
    <ScoutingSummary>{label}</ScoutingSummary>
    <div className={filters ? 'filter-grid scouting-filter-grid' : 'scouting-information-body'}>{children}</div>
  </details>
}

export function ScoutingLeagues({ leagues, selected, onToggle, onToggleAll }: {
  leagues: [number, string][]
  selected: number[]
  onToggle: (id: number) => void
  onToggleAll?: () => void
}) {
  const all = leagues.length > 0 && selected.length === leagues.length
  return <div className="scouting-league-field">
    <span className="scouting-control-label" aria-hidden>Leagues</span>
    <details className="league-picker">
      <ScoutingSummary><span className="sr-only">Leagues: </span>{all ? 'All leagues' : selected.length + ' selected'}</ScoutingSummary>
      <fieldset aria-label="Leagues">
        {onToggleAll && <label><input type="checkbox" checked={all} disabled={!leagues.length} onChange={onToggleAll} />All leagues</label>}
        {leagues.map(([id, name]) => <label key={id}>
          <input type="checkbox" checked={selected.includes(id)} onChange={() => onToggle(id)} /><span>{name}</span>
        </label>)}
      </fieldset>
    </details>
  </div>
}
