import { useQuery } from '@tanstack/react-query'
import { api } from '../api'
import type { Valuation } from '../api'
import { compactMoney, dateLabel, money } from '../format'

export function ValuationAmount({ item }: { item: Pick<Valuation, 'amount_eur'> }) {
  return <span title={money(item.amount_eur)} aria-label={money(item.amount_eur)}>{compactMoney(item.amount_eur)}</span>
}

export function LatestValue({ playerId }: { playerId: number }) {
  const query = useQuery({ queryKey: ['latest-value', playerId], queryFn: ({ signal }) => api.latestValue(playerId, signal) })
  const latest = query.data?.observations[0]
  if (query.isPending) return <span className="muted">Loading…</span>
  if (query.isError) return <button className="text-button" onClick={() => query.refetch()}>Retry value</button>
  return latest ? <><ValuationAmount item={latest} /><small className="cell-note">{dateLabel(latest.observed_on)}</small></>
    : <span className="muted">Unavailable</span>
}

export function EligibleEstimate({ item }: { item: Pick<Valuation, 'amount_eur' | 'observed_on'> | null }) {
  return item ? <><ValuationAmount item={item} /><small className="cell-note">{dateLabel(item.observed_on)}</small></>
    : <span className="muted">Unavailable at cutoff</span>
}
