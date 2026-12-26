import { ChevronLeft, ChevronRight, Search } from 'lucide-react'
import type { ReactNode } from 'react'
import type { Performance } from '../api'
import { number } from '../format'
import { PlayerName, Status } from './Ui'
import './playerResults.css'

export function PlayerResultsTable({ columns, numeric = [], label, busy, children }: {
  columns: readonly string[]
  numeric?: readonly number[]
  label: string
  busy?: boolean
  children: ReactNode
}) {
  return <div className="table-scroll explorer-results player-results-table" tabIndex={0} role="region" aria-label={label} aria-busy={busy}>
    <table><thead><tr>{columns.map((column, index) => <th key={column} scope="col" className={numeric.includes(index) ? 'numeric' : undefined}>{column}</th>)}</tr></thead>
      <tbody>{children}</tbody>
    </table>
  </div>
}

export function PlayerResultIdentity({ row, onInspect }: { row: Performance; onInspect?: () => void }) {
  return <td className="player-result-identity">
    {onInspect ? <button className="player-link text-button" type="button" onClick={onInspect}>{row.player.display_name}</button>
      : <PlayerName row={row} />}
    <small className="cell-note">{row.club}</small>
  </td>
}

export function ResultsToolbar({ title, children }: { title: ReactNode; children?: ReactNode }) {
  return <div className="explore-result-header"><strong aria-live="polite">{title}</strong><div className="row-actions">{children}</div></div>
}

export function ResultsSearch({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  return <div className="search-input results-search"><Search size={17} aria-hidden />
    <input aria-label="Find a player in results" placeholder="Find a player in results" type="search" maxLength={100}
      value={value} onChange={event => onChange(event.target.value)} />
  </div>
}

export function ResultsState({ loading, empty, error, retry }: {
  loading?: boolean
  empty?: string
  error?: Error | null
  retry?: () => void
}) {
  if (loading) return <div className="explore-skeleton" role="status" aria-label="Finding matching profiles">
    {Array.from({ length: 5 }, (_, index) => <span key={index} />)}
  </div>
  return <Status empty={empty} error={error} retry={retry} />
}

export function ResultsPager({ offset, size, count, total, busy, onPage, onSize, sizes = [5, 10, 20, 50], maxOffset }: {
  offset: number; size: number; count: number; total: number; busy?: boolean
  onPage: (offset: number) => void; onSize: (size: number) => void; sizes?: number[]; maxOffset?: number
}) {
  return <div className="pager player-results-pager">
    <span>{offset + 1}–{offset + count} of {number(total)} profiles</span><div>
      <label className="inline-field">Rows per page <select value={size} onChange={event => onSize(Number(event.target.value))}>
        {[...new Set([...sizes, size])].sort((a, b) => a - b).map(value => <option key={value} value={value}>{value}</option>)}
      </select></label>
      <button className="icon-button" aria-label="Previous page" disabled={offset === 0 || busy}
        onClick={() => onPage(Math.max(0, offset - size))}><ChevronLeft size={17} aria-hidden /></button>
      <button className="icon-button" aria-label="Next page" disabled={offset + size >= total || (maxOffset !== undefined && offset + size > maxOffset) || busy}
        onClick={() => onPage(offset + size)}><ChevronRight size={17} aria-hidden /></button>
    </div>
  </div>
}
