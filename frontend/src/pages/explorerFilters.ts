import type { Position, SearchParams } from '../api'
import { validCutoff } from '../search'

export const directoryFilters = [
  ['club_id', 'club', 'Club'], ['competition_id', 'competition', 'Competition'], ['season_id', 'season', 'Season'],
] as const

export const numericFilters = [
  ['min_minutes', 'Minimum minutes', 0, 2147483647],
] as const
export const ageFilters = [['min_age', 'Minimum age', 0, 120], ['max_age', 'Maximum age', 0, 120]] as const

export const positions: Position[] = ['goalkeeper', 'defender', 'midfielder', 'forward', 'unknown']
export type Budget = Required<Pick<SearchParams, 'max_value_eur' | 'valuation_provider' | 'valuation_as_of'>>
export type FilterKey = Exclude<keyof SearchParams, 'q' | 'sort' | 'limit' | 'offset' | 'min_birth_year' | 'max_birth_year' | 'min_value_eur' | 'max_value_eur' | 'valuation_provider'> | 'valuation_millions'
export type Draft = Partial<Record<FilterKey, string>>

export function eurosFromMillions(amount: string): { euros?: number; error?: string } {
  if (!amount.trim()) return {}
  const parts = /^(\d+)(?:\.(\d{1,6}))?$/.exec(amount.trim())
  if (!parts) return { error: 'Enter a positive amount in millions of euros, with up to six decimal places.' }
  const euros = Number(parts[1] + (parts[2] ?? '').padEnd(6, '0'))
  if (!Number.isSafeInteger(euros) || euros <= 0) return { error: 'Enter a positive amount within the supported EUR range.' }
  return { euros }
}

export function budgetFilter(amount: string, cutoff: string, provider?: string | null): { budget?: Budget; error?: string } {
  const { euros, error } = eurosFromMillions(amount)
  if (euros === undefined) return { error }
  if (!provider) return { error: 'The valuation source is unavailable. Check the backend dataset configuration.' }
  if (!validCutoff(cutoff)) return { error: 'Enter a valid valuation date.' }
  return { budget: { max_value_eur: euros, valuation_provider: provider, valuation_as_of: cutoff } }
}

export function scoutFilters(draft: Draft, cutoff: string, provider?: string | null) {
  const filters: SearchParams = {}
  for (const [key, label, min, max] of [
    ...numericFilters, ...ageFilters, ...directoryFilters.map(([key, , label]) => [key, label + ' ID', 1, 2147483647] as const),
  ]) {
    const raw = draft[key]?.trim()
    if (!raw) continue
    const value = Number(raw)
    if (!/^\d+$/.test(raw) || !Number.isSafeInteger(value) || value < min || value > max)
      return { error: `${label} must be a whole number from ${min} to ${max}.` }
    // Zero is accepted by the API, but a zero minimum does not narrow results.
    if (key !== 'min_minutes' || value > 0) filters[key] = value
  }
  if (filters.min_age !== undefined && filters.max_age !== undefined && filters.min_age > filters.max_age)
    return { error: 'Minimum age must not exceed maximum age.' }
  if (draft.position) filters.position = draft.position as Position
  if (draft.nationality?.trim()) filters.nationality = draft.nationality.trim()
  const { budget, error } = budgetFilter(draft.valuation_millions ?? '', cutoff, provider)
  return { filters: { ...filters, ...budget }, budget, error }
}
