import { createContext, useContext, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './api'
import type { Performance } from './api'

export const useCatalogue = () => useQuery({ queryKey: ['catalogue'], queryFn: ({ signal }) => api.catalogue(signal) })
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

interface ComparisonState {
  selected: Performance[]
  toggle: (row: Performance) => void
  clear: () => void
  replace: (rows: Performance[]) => void
  issue: string
}
const Comparison = createContext<ComparisonState | null>(null)

export const compatible = (a: Performance, b: Performance) => a.season === b.season && a.provider === b.provider

export function ComparisonProvider({ children }: { children: ReactNode }) {
  const [selected, setSelected] = useState<Performance[]>([])
  const [issue, setIssue] = useState('')
  const value = useMemo<ComparisonState>(() => ({
    selected, issue,
    clear: () => { setSelected([]); setIssue('') },
    replace: (rows) => { setSelected(rows); setIssue('') },
    toggle: (row) => {
      setIssue('')
      if (selected.some((entry) => entry.profile_id === row.profile_id)) {
        setSelected(selected.filter((entry) => entry.profile_id !== row.profile_id))
      } else if (selected.length === 3) {
        setIssue('Remove one profile before adding another.')
      } else if (selected[0] && !compatible(selected[0], row)) {
        setIssue('Choose profiles from the same season and performance provider.')
      } else {
        setSelected([...selected, row])
      }
    },
  }), [selected, issue])
  return <Comparison.Provider value={value}>{children}</Comparison.Provider>
}

export function useComparison() {
  const state = useContext(Comparison)
  if (!state) throw new Error('Comparison provider is missing.')
  return state
}
