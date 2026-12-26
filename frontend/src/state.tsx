import { createContext, useContext, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './api'
import type { Performance } from './api'

export const useCatalogue = (enabled = true) => useQuery({ queryKey: ['catalogue'], enabled, queryFn: ({ signal }) => api.catalogue(signal) })
export const useDataset = (enabled = true) => useQuery({
  queryKey: ['dataset-metadata'], enabled, queryFn: ({ signal }) => api.dataset(signal),
})
export const useShortlist = () => useQuery({ queryKey: ['shortlist'], queryFn: ({ signal }) => api.shortlist(signal) })
export const profileQuery = (id: number) => ({ queryKey: ['profile', id], queryFn: ({ signal }: { signal: AbortSignal }) => api.profile(id, signal) })
export const historyQuery = (id: number) => ({ queryKey: ['history', id], queryFn: ({ signal }: { signal: AbortSignal }) => api.history(id, signal) })

export function useSave() {
  const client = useQueryClient()
  return useMutation({
    mutationKey: ['save-player'],
    mutationFn: ({ id, saved }: { id: number; saved: boolean }) => api.save(id, saved),
    onSuccess: () => client.invalidateQueries({ queryKey: ['shortlist'] }),
  })
}

export type ComparisonSlots = [Performance | null, Performance | null, Performance | null]

interface ComparisonState {
  selected: Performance[]
  slots: ComparisonSlots
  replaceSlots: (slots: ComparisonSlots) => void
  toggle: (row: Performance) => void
  clear: () => void
  replace: (rows: Performance[]) => void
  issue: string
}
const Comparison = createContext<ComparisonState | null>(null)

export const compatible = (a: Performance, b: Performance) => a.season === b.season && a.provider === b.provider

export function ComparisonProvider({ children }: { children: ReactNode }) {
  const [slots, setSlots] = useState<ComparisonSlots>([null, null, null])
  const [issue, setIssue] = useState('')
  const value = useMemo<ComparisonState>(() => {
    const selected = slots.filter(row => row !== null)
    return {
      selected, slots, issue,
      clear: () => { setSlots([null, null, null]); setIssue('') },
      replace: (rows) => { setSlots([rows[0] ?? null, rows[1] ?? null, rows[2] ?? null]); setIssue('') },
      replaceSlots: (next) => { setSlots(next); setIssue('') },
      toggle: (row) => {
        const next: ComparisonSlots = [...slots]
        const existing = slots.findIndex(entry => entry?.profile_id === row.profile_id)
        const empty = slots.indexOf(null)
        if (existing >= 0) {
          next[existing] = null
        } else if (empty < 0) {
          setIssue('Remove one profile before adding another.')
          return
        } else if (selected[0] && !compatible(selected[0], row)) {
          setIssue('Choose profiles from the same season and performance provider.')
          return
        } else {
          next[empty] = row
        }
        setSlots(next)
        setIssue('')
      },
    }
  }, [slots, issue])
  return <Comparison.Provider value={value}>{children}</Comparison.Provider>
}

export function useComparison() {
  const state = useContext(Comparison)
  if (!state) throw new Error('Comparison provider is missing.')
  return state
}
