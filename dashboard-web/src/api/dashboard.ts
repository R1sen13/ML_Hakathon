import { apiRequest } from './client'

export type OverviewMetrics = {
  clients_total: number
  categories_total: number
  eligible_categories_total: number | null
  effects_scenarios_total: number
  budget_share_pct: number
  budget_limit_rub: number | null
  max_categories_per_client_month: number
  rate_grid_pct: number[]
  segments_total?: number | null
  budget_spent_rub?: number | null
  budget_used_pct?: number | null
  estimated_profit_rub?: number | null
}

export type Category = {
  category_id: number
  name: string
  cashback_eligible: boolean
  rates_pct: number[]
}

export type ClientsResponse = {
  total: number
  items: Array<{ user_id: number; spend_rub: number }>
}

export type Segment = {
  segment_id: number
  clients: number
  clients_with_history: number
  median_monthly_spend_2024_rub: number
  median_annual_income_rub: number
}

export type Recommendation = {
  segment_id: number
  category_id: number
  rate_pct: number
  name: string
  expected_profit_rub_quarter: number
  budget_cost_rub_quarter: number
  reliability: number
  [key: string]: number | string
}

export type Effect = {
  segment_id: number
  category_id: number
  rate_pct: number
  uplift_per_s0: number
  profit_per_s0: number
  reliability: number
  [key: string]: number | string
}

export type ChartResponse = {
  chart_id: string
  points: Array<Record<string, unknown>>
}

export type CashbackPrediction = {
  category_id: number
  rate_pct: number
  horizon_months: number
  uplift_rub_per_client: number
  cashback_rub_per_client: number
  profit_rub_per_client: number
  n_obs: number
  low_sample: boolean
}

export function getOverviewMetrics() {
  return apiRequest<OverviewMetrics>('/api/metrics/overview')
}

export function getCategories() {
  return apiRequest<{ items: Category[] }>('/api/categories')
}

export function getClients(params: {
  categoryIds?: number[]
  start?: string
  end?: string
  limit?: number
  offset?: number
}) {
  const query = new URLSearchParams()

  params.categoryIds?.forEach((categoryId) => query.append('category_ids', String(categoryId)))
  if (params.start) query.set('start', params.start)
  if (params.end) query.set('end', params.end)
  query.set('limit', String(params.limit ?? 50))
  query.set('offset', String(params.offset ?? 0))

  return apiRequest<ClientsResponse>(`/api/clients?${query.toString()}`)
}

export function getSegments() {
  return apiRequest<{ items: Segment[] }>('/api/segments')
}

export function getRecommendations() {
  return apiRequest<{ items: Recommendation[] }>('/api/recommendations')
}

export function getEffects(params: { segmentId?: number; categoryId?: number; ratePct?: number } = {}) {
  const query = new URLSearchParams()
  if (params.segmentId !== undefined) query.set('segment_id', String(params.segmentId))
  if (params.categoryId !== undefined) query.set('category_id', String(params.categoryId))
  if (params.ratePct !== undefined) query.set('rate_pct', String(params.ratePct))
  const suffix = query.toString() ? `?${query.toString()}` : ''
  return apiRequest<{ items: Effect[] }>(`/api/effects${suffix}`)
}

export function getChart(chartId: string) {
  return apiRequest<ChartResponse>(`/api/charts/${chartId}`)
}

export function predictCashback(categoryId: number, ratePct: number) {
  return apiRequest<CashbackPrediction>('/api/predictions/cashback', {
    method: 'POST',
    body: JSON.stringify({ category_id: categoryId, rate_pct: ratePct }),
  })
}

export function getHealth() {
  return apiRequest<{ status: string }>('/health')
}
