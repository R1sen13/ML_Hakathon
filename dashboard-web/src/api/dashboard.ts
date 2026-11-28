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
