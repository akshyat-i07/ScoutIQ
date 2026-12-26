import { useLayoutEffect, useRef, useState } from 'react'
import type { Performance, SimilarityParams, SimilarityRanking } from '../api'
import type { Draft } from './explorerFilters'

const storageKey = 'scoutiq:similarity:v1'
export const similarityCache = { staleTime: Infinity, gcTime: 15 * 60_000 }
export const similaritySorts = {
  rank: 'Ranking order',
  similarity_desc: 'Similarity — Highest first', similarity_asc: 'Similarity — Lowest first',
  age_asc: 'Age — Youngest first', age_desc: 'Age — Oldest first',
  value_asc: 'Market value — Lowest first', value_desc: 'Market value — Highest first',
  minutes: 'Minutes played — Highest first', minutes_asc: 'Minutes played — Lowest first',
  name: 'Player name — A to Z', name_desc: 'Player name — Z to A',
} as const

type Reference = Pick<Performance, 'profile_id' | 'club' | 'competition' | 'competition_id' | 'season' | 'minutes'>
  & { player: Pick<Performance['player'], 'id' | 'display_name'> }

interface SimilaritySession {
  reference?: Reference
  analysisPosition?: string
  leagueIds?: number[]
  sort: keyof typeof similaritySorts
  rankingMode: SimilarityRanking
  draft: Draft
  budgets: { minimum: string; maximum: string }
  minimumMinutes: string
  topK: string
  submitted?: SimilarityParams
  expanded?: number
  offset?: number
  pageSize?: number
  scrollTop: number
}

function defaults(): SimilaritySession {
  return { sort: 'rank', rankingMode: 'pure', draft: {}, budgets: { minimum: '', maximum: '' },
    minimumMinutes: '900', topK: '10', scrollTop: 0 }
}

function readSession(): SimilaritySession {
  try {
    const raw = window.sessionStorage.getItem(storageKey)
    if (raw) {
      const saved = JSON.parse(raw) as SimilaritySession
      if (Object.hasOwn(similaritySorts, saved.sort)
          && (!saved.submitted || saved.submitted.profile_id === saved.reference?.profile_id)) return saved
    }
  } catch {
    // Storage can be disabled or contain outdated data.
  }
  return defaults()
}

function persist(state?: SimilaritySession) {
  try {
    if (state) window.sessionStorage.setItem(storageKey, JSON.stringify(state))
    else window.sessionStorage.removeItem(storageKey)
  } catch {
    // The active search still works if browser storage is unavailable.
  }
}

export function useSimilaritySession() {
  const [session, setSession] = useState(readSession)
  const current = useRef(session)
  const initialScroll = useRef(session.scrollTop)
  const latestScroll = useRef(session.scrollTop)
  const restored = useRef(false)
  const stored = useRef(false)
  const leaving = useRef(false)

  useLayoutEffect(() => {
    const track = () => { if (restored.current && !leaving.current) latestScroll.current = window.scrollY }
    // Save the last scroll within this route before reload or unmount shrinks the page.
    const save = () => {
      if (stored.current || current.current.reference || current.current.submitted) {
        persist({ ...current.current, scrollTop: latestScroll.current })
      }
    }
    window.addEventListener('scroll', track, { passive: true })
    window.addEventListener('pagehide', save)
    return () => {
      window.removeEventListener('scroll', track)
      window.removeEventListener('pagehide', save)
      save()
    }
  }, [])

  function rememberScroll() {
    latestScroll.current = window.scrollY
    leaving.current = true
    persist({ ...current.current, scrollTop: latestScroll.current })
  }

  function update(patch: Partial<SimilaritySession>) {
    const next = { ...current.current, ...patch, scrollTop: latestScroll.current }
    current.current = next
    stored.current = true
    setSession(next)
    persist(next)
  }

  function clear() {
    const next = defaults()
    current.current = next
    stored.current = false
    leaving.current = false
    initialScroll.current = 0
    latestScroll.current = 0
    setSession(next)
    persist()
    window.scrollTo(0, 0)
  }

  return { session, update, clear, initialScroll, latestScroll, restored, rememberScroll }
}

export function useSimilarityScroll(state: ReturnType<typeof useSimilaritySession>, ready: boolean) {
  const { initialScroll, latestScroll, restored } = state
  useLayoutEffect(() => {
    if (!ready || restored.current) return
    window.scrollTo(0, initialScroll.current)
    latestScroll.current = window.scrollY
    restored.current = true
  }, [initialScroll, latestScroll, ready, restored])
}
