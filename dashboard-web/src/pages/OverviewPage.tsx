import { useEffect, useMemo, useRef, useState } from 'react'
import { getCategories, getClients, getOverviewMetrics, type Category, type OverviewMetrics } from '../api/dashboard'

import { DeliveryCharts } from './DeliveryCharts'
import rules from '../../../ml_model/shared/offer_rules.json'
import { budget, segment_stats } from '../../../ml_model/delivery/chart_data.json'

type FilterName = 'segment' | 'category' | 'rate' | 'period'

const staticFilters: Array<{ name: FilterName; label: string; options: string[] }> = [
  { name: 'segment', label: 'Сегмент', options: ['Все', ...segment_stats.map(row => `Сегмент ${row.segment_id}`)] },
  { name: 'category', label: 'Категория', options: ['Все'] },
  { name: 'rate', label: 'Ставка', options: ['Все', '1%', '2%', '3%', '5%', '7%', '10%'] },
  { name: 'period', label: 'Период', options: ['Янв—Сен 2025', 'Янв—Июн 2025'] },
]

const fallbackMetrics: OverviewMetrics = {
  clients_total: budget.clients,
  categories_total: 0,
  eligible_categories_total: null,
  effects_scenarios_total: 0,
  budget_share_pct: rules.budget_share_of_organic_spend * 100,
  budget_limit_rub: null,
  max_categories_per_client_month: rules.max_categories_per_client_month,
  rate_grid_pct: [],
}

type FilterSelectProps = {
  value: string
  options: string[]
  onChange: (value: string) => void
}

function FilterSelect({ value, options, onChange }: FilterSelectProps) {
  const [isOpen, setIsOpen] = useState(false)
  const selectRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    function closeOnOutsideClick(event: MouseEvent) {
      if (selectRef.current && !selectRef.current.contains(event.target as Node)) setIsOpen(false)
    }

    document.addEventListener('mousedown', closeOnOutsideClick)
    return () => document.removeEventListener('mousedown', closeOnOutsideClick)
  }, [])

  function chooseOption(option: string) {
    onChange(option)
    setIsOpen(false)
  }

  return (
    <div className={`filter-select ${isOpen ? 'filter-select--open' : ''}`} ref={selectRef}>
      <button className="filter-select__trigger" type="button" onClick={() => setIsOpen((open) => !open)} aria-expanded={isOpen}>
        <span>{value}</span>
        <span className="filter-select__arrow" aria-hidden="true">⌄</span>
      </button>
      {isOpen && (
        <div className="filter-select__menu" role="listbox">
          {options.map((option) => (
            <button className={`filter-select__option ${option === value ? 'filter-select__option--selected' : ''}`} type="button" role="option" aria-selected={option === value} key={option} onClick={() => chooseOption(option)}>
              {option}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

type CategoryModalProps = {
  value: string
  categories: Category[]
  onChange: (value: string) => void
  onClose: () => void
}

function CategoryModal({ value, categories, onChange, onClose }: CategoryModalProps) {
  return (
    <div className="category-modal-backdrop" role="presentation" onMouseDown={onClose}>
      <section className="category-modal" role="dialog" aria-modal="true" aria-labelledby="category-modal-title" onMouseDown={(event) => event.stopPropagation()}>
        <div className="category-modal__header">
          <div>
            <p className="category-modal__eyebrow">Фильтр обзора</p>
            <h2 id="category-modal-title">Выберите категорию</h2>
          </div>
          <button className="category-modal__close" type="button" onClick={onClose} aria-label="Закрыть окно">×</button>
        </div>
        <div className="category-modal__list" role="listbox" aria-label="Категории кэшбэка">
          <button className={`category-modal__option ${value === 'Все' ? 'category-modal__option--selected' : ''}`} type="button" onClick={() => { onChange('Все'); onClose() }}>
            <span>Все категории</span>
            {value === 'Все' && <span className="category-modal__check">✓</span>}
          </button>
          {categories.map((category) => (
            <button className={`category-modal__option ${value === category.name ? 'category-modal__option--selected' : ''}`} type="button" key={category.category_id} onClick={() => { onChange(category.name); onClose() }}>
              <span>{category.name}</span>
              {value === category.name && <span className="category-modal__check">✓</span>}
            </button>
          ))}
        </div>
      </section>
    </div>
  )
}

export function OverviewPage() {
  const [metrics, setMetrics] = useState<OverviewMetrics>(fallbackMetrics)
  const [categories, setCategories] = useState<Category[]>([])
  const [filteredClientTotal, setFilteredClientTotal] = useState<number | null>(null)
  const [isCategoryModalOpen, setIsCategoryModalOpen] = useState(false)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [values, setValues] = useState<Record<FilterName, string>>({
    segment: 'Все', category: 'Все', rate: 'Все', period: 'Янв—Сен 2025',
  })

  useEffect(() => {
    let isMounted = true

    Promise.all([getOverviewMetrics(), getCategories()])
      .then(([overviewResponse, categoriesResponse]) => {
        if (!isMounted) return
        setMetrics(overviewResponse)
        setCategories(categoriesResponse.items.filter((category) => category.cashback_eligible))
      })
      .catch(() => {
        if (isMounted) setError('Справочник категорий недоступен. Показаны данные итоговой выгрузки.')
      })
      .finally(() => {
        if (isMounted) setIsLoading(false)
      })

    return () => { isMounted = false }
  }, [])

  useEffect(() => {
    const selectedCategory = categories.find((category) => category.name === values.category)
    const isDefaultFilter = values.category === 'Все' && values.period === 'Янв—Сен 2025'

    if (isDefaultFilter || (values.category !== 'Все' && !selectedCategory)) {
      setFilteredClientTotal(null)
      return
    }

    let isMounted = true
    const [start, end] = values.period === 'Янв—Июн 2025'
      ? ['2025-01', '2025-06']
      : ['2025-01', '2025-09']

    getClients({ categoryIds: selectedCategory ? [selectedCategory.category_id] : undefined, start, end })
      .then((response) => { if (isMounted) setFilteredClientTotal(response.total) })
      .catch(() => { if (isMounted) setError('Фильтр клиентов временно недоступен: подготовленные агрегаты не найдены.') })

    return () => { isMounted = false }
  }, [categories, values.category, values.period])

  const filterConfig = useMemo(() => staticFilters.map((filter) => {
    if (filter.name === 'category') {
      return { ...filter, options: ['Все', ...categories.map((category) => category.name)] }
    }
    if (filter.name === 'rate' && metrics.rate_grid_pct.length > 0) {
      return { ...filter, options: ['Все', ...metrics.rate_grid_pct.map((rate) => `${rate}%`)] }
    }
    return filter
  }), [categories, metrics.rate_grid_pct])

  const metricCards = [
    { label: 'Клиенты', value: (filteredClientTotal ?? metrics.clients_total).toLocaleString('ru-RU') },
    { label: 'Категории', value: metrics.categories_total ? String(metrics.categories_total) : '—' },
    { label: 'Бюджет', value: metrics.budget_share_pct ? `${String(metrics.budget_share_pct).replace('.', ',')}% базы` : '—' },
    { label: 'На клиента', value: metrics.max_categories_per_client_month ? `до ${metrics.max_categories_per_client_month} категорий` : '—' },
  ]

  function updateFilter(name: FilterName, value: string) {
    setValues((current) => ({ ...current, [name]: value }))
  }

  return (
    <div className="dashboard-shell">
      <div className="overview-page">
        <header className="overview-header">
          <div className="title-block">
            <h1>Кэшбэк по сегментам</h1>
          </div>
        </header>

        {error && <div className="api-message api-message--error" role="alert">{error}</div>}

        <section className="metrics-grid" aria-label="Основные показатели" aria-busy={isLoading}>
          {isLoading ? Array.from({ length: 4 }, (_, index) => <article className="metric-card metric-card--loading" key={index}><span /></article>) : metricCards.map((metric) => (
            <article className="metric-card" key={metric.label}>
              <div><p>{metric.label}</p><strong>{metric.value}</strong></div>
            </article>
          ))}
        </section>

        <section className="filters-section" aria-label="Фильтры обзора">
          <div className="filters">
            {filterConfig.map((filter) => (
              <label className="filter" key={filter.name}>
                <span>{filter.label}:</span>
                {filter.name === 'category' ? (
                  <button className="filter-select__trigger filter-select__trigger--modal" type="button" onClick={() => setIsCategoryModalOpen(true)}>
                    <span>{values.category}</span>
                    <span className="filter-select__arrow" aria-hidden="true">⌄</span>
                  </button>
                ) : (
                  <FilterSelect value={values[filter.name]} options={filter.options} onChange={(value) => updateFilter(filter.name, value)} />
                )}
              </label>
            ))}
          </div>
        </section>
        <DeliveryCharts segment={values.segment} rate={values.rate} category={values.category} />
      </div>
      {isCategoryModalOpen && <CategoryModal value={values.category} categories={categories} onChange={(value) => updateFilter('category', value)} onClose={() => setIsCategoryModalOpen(false)} />}
    </div>
  )
}
