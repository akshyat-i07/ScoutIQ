export interface Player {
  id: number
  display_name: string
  birth_year: number | null
  nationality: string | null
}

export interface Performance {
  profile_id: number
  player: Player
  club_id: number
  club: string
  competition_id: number
  competition: string
  season_id: number
  season: string
  approximate_age: number | null
  provider: string
  release: string
  position: string
  minutes: number
  goals: number | null
  assists: number | null
  expected_goals: number | null
  goals_per90: number | null
  assists_per90: number | null
  expected_goals_per90: number | null
  eligible_valuation: Pick<Valuation, 'observed_on' | 'amount_eur'> | null
}

export interface SearchPage { total: number; limit: number; offset: number; results: Performance[] }
export interface ComparisonTemplate { id: string; name: string; position: string }
export interface DatasetMetadata {
  valuation_provider: string | null
  valuation_as_of: string
  comparison_templates: ComparisonTemplate[]
  comparison_min_minutes: number
  scouting_clubs: { id: number; name: string; competition_id: number; competition: string }[]
}
export interface SimilarityParams {
  profile_id: number
  template?: string
  competition_ids: number[]
  club_id?: number
  min_age?: number
  max_age?: number
  min_value_eur?: number
  max_value_eur?: number
  min_minutes: number
  valuation_as_of: string
  top_k: number
  ranking_mode?: SimilarityRanking
}
export type SimilarityRanking = 'pure' | 'balanced' | 'same_league'
export interface RoleEvidence {
  template: string
  label: string
  basis: 'verified' | 'inferred'
  source: string
  explanation: string
  characteristics: string[]
}
export interface AnalysisRole {
  recorded_positions: string[]
  template: string | null
  label: string
  basis: 'verified' | 'inferred' | 'broad_fallback'
  compatible_positions: string[]
  roles: RoleEvidence[]
  explanation: string
  position_evidence: PositionEvidence | null
}
export interface PositionEvidence {
  confidence: string
  total_starts: number
  primary_position: string | null
  primary_family: string | null
  families: Record<string, number>
  source: string
  distribution: { position: string; family: string | null; starts: number; share: number; established: boolean }[]
}
export interface FeatureDifference {
  metric: string; unit: string; reference: number; candidate: number
  reference_scaled: number; candidate_scaled: number; scaled_gap: number
}
export interface SimilarityResults {
  status: 'ok' | 'insufficient_data'
  reference: Performance
  template: string
  analysis_role: AnalysisRole
  scope: string
  leagues: string[]
  candidate_leagues: string[]
  ranking_mode: SimilarityRanking
  ranking_weights: [number, number, number]
  features: string[]
  template_features: number
  cohort_size: number
  valuation_as_of: string
  valuation_provider: string | null
  warnings: string[]
  empty_reason: string | null
  recommendations: { profile: Performance; score: number; feature_coverage: number
    recorded_positions: string[]
    position_evidence: PositionEvidence | null
    role_compatibility: { status: 'verified_direct' | 'verified_versatile' | 'inferred' | 'insufficient_evidence' | 'incompatible'
      evidence: RoleEvidence | null; explanation: string }
    style_similarity: number; performance_similarity: number; league_compatibility: number; ranking_score: number
    group_agreement: Record<string, number>
    exploratory: boolean
    similarities: FeatureDifference[]; differences: FeatureDifference[] }[]
}
export interface MetricValue {
  id: string
  name: string
  unit: string
  category: string
  description: string
  value: number | null
  total: number | null
  percentile: number | null
}
export interface ComparisonMetric {
  id: string
  name: string
  unit: string
  category: string
  description: string
  direction: 'higher' | 'lower' | 'context'
  reference_count: number
  radar: boolean
  values: MetricValue[]
}
export interface ComparisonAnalysis {
  template: string
  position: string
  competitions: string[]
  reference_count: number
  minimum_minutes: number
  season: string
  provider: string
  warnings: string[]
  metrics: ComparisonMetric[]
}
export interface Profile { player: Player; performances: Performance[]; profile_metrics: Record<number, MetricValue[]> }
export interface Valuation { provider: string; release: string; observed_on: string; amount_eur: number }
export interface History { player_id: number; observations: Valuation[] }
export interface ShortlistItem { player: Player; added_at: string }
export type Sort = 'name' | 'minutes' | 'goals' | 'age' | 'value_asc' | 'value_desc'
export type Position = 'goalkeeper' | 'defender' | 'midfielder' | 'forward' | 'unknown'
export interface SearchParams {
  q?: string
  club_id?: number
  competition_id?: number
  season_id?: number
  position?: Position
  nationality?: string
  min_minutes?: number
  min_birth_year?: number
  max_birth_year?: number
  min_age?: number
  max_age?: number
  min_value_eur?: number
  max_value_eur?: number
  valuation_provider?: string
  valuation_as_of?: string
  sort?: Sort
  limit?: number
  offset?: number
}

const base = (import.meta.env.VITE_API_URL || '/api/v1').replace(/\/$/, '')

export interface RecruitmentRequest {
  position: string
  priorities: Record<string, number>
  season: string
  competition_ids?: number[] | null
  club_id?: number | null
  nationality?: string | null
  min_age?: number | null
  max_age?: number | null
  min_value_eur?: number | null
  max_value_eur?: number | null
  min_minutes: number
  valuation_as_of?: string | null
  limit: number
  offset?: number
  player_query?: string
  include_analysis?: boolean
  sort?: 'score' | 'score_asc' | 'age_asc' | 'age_desc' | 'value_asc' | 'value_desc'
    | 'minutes' | 'minutes_asc' | 'name' | 'name_desc' | 'attribute_asc' | 'attribute_desc'
  sort_attribute?: string
}

export interface AssistantPending {
  code: string
  question: string
  choices: string[]
}

export interface AssistantResponse {
  code?: string
  pending?: AssistantPending | null
  concepts?: Record<string, string>
  focus?: string | null
  status: 'completed' | 'clarification_required' | 'unsupported_request'
  summary: string
  questions: string[]
  unsupported: string[]
  ambiguous: string[]
  assumptions: string[]
  proxies: string[]
  state: RecruitmentRequest | null
  results: RecruitmentResult | null
}

export interface RecruitmentOptions {
  seasons: string[]
  positions: Record<string, { label: string; attributes: { name: string; label: string; limitation: string | null; additional?: boolean
    metrics: { key: string; name: string; unit: string; formula: string; direction: 'higher' | 'lower' }[] }[] }>
}

export interface RecruitmentRecommendation {
  profile: Performance
  rank: number
  score: number
  position_evidence: PositionEvidence | null
  compatibility: { status: string; explanation: string; evidence: RoleEvidence | null }
  attributes: { name: string; score: number; weight: number
    metrics: { key: string; name: string; unit: string; value: number; percentile: number; reference_count: number }[] }[]
  strongest: string
  weakest: string
  observed_metrics: number
  exposure: Record<string, number>
  analysis: ComparisonAnalysis | null
}

interface RecruitmentExclusions { missing: number; exposure: number; both: number }

export interface RecruitmentResult {
  leagues: string[]
  season: string
  min_cohort_minutes: number
  cohort_size: number
  candidate_count: number
  hard_filtered_count: number
  scored_count: number
  incomplete_count: number
  total_ranked: number
  matching_ranked: number
  exclusions: RecruitmentExclusions
  exclusions_by_attribute: Record<string, RecruitmentExclusions>
  unscored_matches: { profile: Performance; reasons: Record<string, ('missing' | 'exposure')[]> }[]
  valuation_as_of: string
  valuation_provider: string | null
  warnings: string[]
  empty_reason: string | null
  recommendations: RecruitmentRecommendation[]
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(base + path, init)
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new Error('Cannot reach ScoutIQ. Check that the local backend is running.')
  }
  if (!response.ok) {
    const fallback = response.status === 503 || response.status === 502
      ? 'The local ScoutIQ service is unavailable.' : `Request failed (HTTP ${response.status}).`
    const error = await response.json().catch(() => null)
    const detail = error?.detail
    const message = typeof detail === 'string' ? detail
      : Array.isArray(detail) ? detail.map((entry: { msg: string }) => entry.msg).join(' ') : fallback
    const code = response.headers.get('X-ScoutIQ-Error-Code')
    const retryable = !code || ['rate_limit', 'timeout', 'network', 'outage', 'invalid_response'].includes(code)
    const reference = response.headers.get('X-ScoutIQ-Request-ID')
    const diagnostic = reference && ['invalid_response', 'internal_error'].includes(code ?? '')
      ? ` Reference ${reference}.` : ''
    throw Object.assign(new Error(message + diagnostic), { retryable, code })
  }
  return (response.status === 204 ? undefined : await response.json()) as T
}

export const api = {
  assistant: (message: string, previous: RecruitmentRequest | undefined, clarification_context: string[], signal: AbortSignal,
    context: { concepts?: Record<string, string>; focus?: string | null; pending_question?: string; pending?: AssistantPending }) =>
    request<AssistantResponse>('/ai/recruitment/search', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, signal,
      body: JSON.stringify({ message, previous, clarification_context, ...context }),
    }),
  recruitmentOptions: () => request<RecruitmentOptions>('/recruitment/options'),
  recruit: (body: RecruitmentRequest) => request<RecruitmentResult>('/recruitment/search', {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
  }),
  similarityRole: (id: number, signal?: AbortSignal) => request<AnalysisRole>(`/similarity/role?profile_id=${id}`, { signal }),
  similarity(params: SimilarityParams, signal?: AbortSignal) {
    const query = new URLSearchParams()
    for (const [name, value] of Object.entries(params)) {
      if (Array.isArray(value)) value.forEach((id) => query.append(name, String(id)))
      else if (value !== undefined) query.set(name, String(value))
    }
    return request<SimilarityResults>(`/similarity?${query}`, { signal })
  },
  dataset: (signal?: AbortSignal) => request<DatasetMetadata>('/dataset', { signal }),
  search(params: SearchParams, signal?: AbortSignal) {
    const query = new URLSearchParams()
    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined && value !== '') query.set(key, String(value))
    }
    return request<SearchPage>(`/players?${query}`, { signal })
  },
  profile: (id: number, signal?: AbortSignal) => request<Profile>(`/players/${id}`, { signal }),
  latestValue: (id: number, signal?: AbortSignal) => request<History>(`/players/${id}/valuations?limit=1`, { signal }),
  async history(id: number, signal?: AbortSignal): Promise<History> {
    const observations: Valuation[] = []
    const limit = 100
    for (let offset = 0; offset <= 100_000; offset += limit) {
      const result = await request<History>(`/players/${id}/valuations?limit=${limit}&offset=${offset}`, { signal })
      observations.push(...result.observations)
      if (result.observations.length < limit) return { player_id: id, observations }
    }
    throw new Error('Valuation history exceeds the available API paging range.')
  },
  compare(ids: number[], signal?: AbortSignal) {
    const query = new URLSearchParams(ids.map((id) => ['profile_id', String(id)]))
    return request<Performance[]>(`/comparisons?${query}`, { signal })
  },
  compareMetrics(ids: number[], template: string, league: number | null, minutes: number, signal?: AbortSignal) {
    const query = new URLSearchParams(ids.map((id) => ['profile_id', String(id)]))
    query.set('template', template)
    query.set('min_minutes', String(minutes))
    if (league !== null) query.set('competition_id', String(league))
    return request<ComparisonAnalysis>(`/comparisons/metrics?${query}`, { signal })
  },
  shortlist: (signal?: AbortSignal) => request<ShortlistItem[]>('/shortlist', { signal }),
  save: (id: number, saved: boolean) => request<void>(`/shortlist/${id}`, { method: saved ? 'PUT' : 'DELETE' }),
  async catalogue(signal?: AbortSignal, criteria: SearchParams = {}) {
    const results: Performance[] = []
    const limit = 100
    for (let offset = 0; offset <= 100_000; offset += limit) {
      const page = await api.search({ ...criteria, offset, limit }, signal)
      results.push(...page.results)
      if (page.results.length < limit || results.length >= page.total) return results
    }
    throw new Error('The player catalogue exceeds the available API paging range.')
  },
}
