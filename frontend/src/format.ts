import type { Performance, Valuation } from './api'

const count = new Intl.NumberFormat('en-GB', { maximumFractionDigits: 2 })
const euros = new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'EUR', maximumFractionDigits: 0 })
const day = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeZone: 'UTC' })
export const number = (value: number | null) => value === null ? '—' : count.format(value)
export const money = (value: number) => euros.format(value)
export const valuationSourceLabel = (provider: string) => ({
  'transfermarkt-kaggle': 'Transfermarkt data via David Caribou',
  'synthetic-values': 'ScoutIQ synthetic valuations',
}[provider] ?? provider)
export function compactMoney(value: number) {
  if (value < 1_000) return money(value)
  const [divisor, suffix] = value >= 1_000_000_000 ? [1_000_000_000, 'B']
    : value >= 1_000_000 ? [1_000_000, 'M'] : [1_000, 'K']
  return `€${count.format(value / Number(divisor))}${suffix}`
}
export const dateLabel = (iso: string) => day.format(new Date(iso))
export const role = (value: string) => value.charAt(0).toUpperCase() + value.slice(1)
export const isSynthetic = (row: Performance) => row.provider.startsWith('synthetic-')
export const profileLink = (row: Performance) => `/players/${row.player.id}?profile=${row.profile_id}`

export function ageLabel(row: Performance, compact = false) {
  if (row.approximate_age === null) return compact ? 'N/A' : 'Birth year unavailable'
  return `~${row.approximate_age}${compact ? '' : ' years'}`
}

export function estimate(observations: Valuation[], provider: string, cutoff: string) {
  const item = observations.find((value) => value.provider === provider && value.observed_on <= cutoff)
  if (!item) return { status: 'Unavailable' as const, item: undefined }
  const age = (Date.parse(cutoff) - Date.parse(item.observed_on)) / 86_400_000
  return { status: age > 180 ? 'Stale' as const : 'Available' as const, item }
}
