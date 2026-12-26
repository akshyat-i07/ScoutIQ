import type { ReactNode } from 'react'
import { useMutationState } from '@tanstack/react-query'
import { AlertCircle, BarChart3, Bookmark, Check, Database, LoaderCircle, Plus, Search } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'
import type { Performance } from '../api'
import { useComparison, useSave, useShortlist } from '../state'
import { profileLink } from '../format'

export function Heading({ title, description, action }: { title: string; description?: string; action?: ReactNode }) {
  return <div className="page-heading"><div><h1>{title}</h1>{description && <p>{description}</p>}</div>{action}</div>
}

export function Status({ loading, error, empty, retry }: {
  loading?: boolean; error?: Error | null; empty?: string; retry?: () => void
}) {
  return <div className="status" role={error ? 'alert' : 'status'}>
    {loading ? <LoaderCircle size={20} className="spin" aria-hidden /> : error ? <AlertCircle size={20} aria-hidden /> : <Search size={20} aria-hidden />}
    <p>{loading ? 'Loading…' : error?.message || empty}</p>
    {error && retry && <button className="button" onClick={retry}>Try again</button>}
  </div>
}

export function SaveButton({ playerId, compact = false, confirmPulse = false }: {
  playerId: number; compact?: boolean; confirmPulse?: boolean
}) {
  const shortlist = useShortlist()
  const save = useSave()
  const pending = useMutationState({
    filters: { mutationKey: ['save-player'], status: 'pending',
      predicate: ({ state }) => (state.variables as { id: number } | undefined)?.id === playerId },
  }).length > 0
  const saved = shortlist.data?.some((entry) => entry.player.id === playerId) ?? false
  const label = saved ? 'Remove from shortlist' : 'Add to shortlist'
  return <span className="action-wrap">
    <button type="button" aria-label={label} title={label} aria-pressed={saved}
      className={`${compact ? 'icon-button' : 'button'}${saved ? ' selected' : ''}${confirmPulse && saved && save.isSuccess ? ' explore-save-confirmed' : ''}`}
      disabled={!shortlist.isSuccess || pending} onClick={() => save.mutate({ id: playerId, saved: !saved })}>
      {saved ? <Check size={16} aria-hidden /> : <Bookmark size={16} aria-hidden />}{!compact && label}
    </button>
    {save.isError && <small className="inline-error" role="alert">{save.error.message}</small>}
    {shortlist.isError && !compact && <small className="inline-error" role="alert">{shortlist.error.message}</small>}
  </span>
}

export function CompareButton({ row, compact = false }: { row: Performance; compact?: boolean }) {
  const { selected, toggle } = useComparison()
  const added = selected.some((item) => item.profile_id === row.profile_id)
  const label = added ? 'Remove from comparison' : 'Add to comparison'
  return <button type="button" aria-label={label} title={label} aria-pressed={added}
    className={`${compact ? 'icon-button' : 'button'}${added ? ' selected' : ''}`} onClick={() => toggle(row)}>
    {added ? <Check size={16} aria-hidden /> : compact ? <BarChart3 size={16} aria-hidden /> : <Plus size={16} aria-hidden />}
    {!compact && label}
  </button>
}

export function DatasetBadge({ rows }: { rows: Performance[] }) {
  const synthetic = rows.some((row) => row.provider.startsWith('synthetic-'))
  const authorized = rows.some((row) => !row.provider.startsWith('synthetic-'))
  return <span className="pill"><Database size={13} aria-hidden />{synthetic ? authorized ? 'Mixed sources' : 'Synthetic dataset' : 'Historical dataset'}</span>
}

export function PlayerName({ row }: { row: Performance }) {
  const { pathname } = useLocation()
  return <Link className="player-link" to={profileLink(row)} state={{ profileOrigin: pathname }}>{row.player.display_name}</Link>
}
