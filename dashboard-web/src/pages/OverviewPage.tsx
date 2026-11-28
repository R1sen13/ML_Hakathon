import { useEffect, useRef, useState } from 'react'

type FilterName = 'segment' | 'category' | 'rate' | 'period'

const filters: Array<{ name: FilterName; label: string; options: string[] }> = [
  { name: 'segment', label: 'Сегмент', options: ['Все', 'Массовый', 'Affluent', 'Premium'] },
  { name: 'category', label: 'Категория', options: ['Все', 'Электроника', 'Хобби', 'Красота'] },
  { name: 'rate', label: 'Ставка', options: ['Все', '3%', '5%'] },
  { name: 'period', label: 'Период', options: ['Янв—Сен 2025', 'Янв—Июн 2025'] },
]

const metrics = [
  { label: 'Клиенты', value: '1 535' },
  { label: 'Сегменты', value: '4' },
  { label: 'Бюджет', value: '0,25% базы' },
  { label: 'На сегмент', value: 'до 3 категорий' },
]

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

export function OverviewPage() {
  const [values, setValues] = useState<Record<FilterName, string>>({
    segment: 'Все', category: 'Все', rate: 'Все', period: 'Янв—Сен 2025',
  })

  function updateFilter(name: FilterName, value: string) {
    setValues((current) => ({ ...current, [name]: value }))
  }

  return (
    <div className="dashboard-shell">
      <main className="overview-page">
        <header className="overview-header">
          <div className="title-block">
            <h1>Обзор данных</h1>
          </div>
        </header>

        <section className="metrics-grid" aria-label="Основные показатели">
          {metrics.map((metric) => (
            <article className="metric-card" key={metric.label}>
              <div><p>{metric.label}</p><strong>{metric.value}</strong></div>
            </article>
          ))}
        </section>

        <section className="filters-section" aria-label="Фильтры обзора">
          <div className="filters">
            <span className="filters-title">Фильтры</span>
            {filters.map((filter) => (
              <label className="filter" key={filter.name}>
                <span>{filter.label}:</span>
                <FilterSelect value={values[filter.name]} options={filter.options} onChange={(value) => updateFilter(filter.name, value)} />
              </label>
            ))}
          </div>
        </section>
      </main>
    </div>
  )
}
