import { useEffect, useState } from 'react'
import { getSegments, type Segment } from '../api/dashboard'

const rub = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 0 })

export function SegmentsPage() {
  const [items, setItems] = useState<Segment[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    getSegments().then((data) => setItems(data.items)).catch(() => setError('Не удалось загрузить сегменты')).finally(() => setLoading(false))
  }, [])

  return <section className="data-page">
    <div className="data-page__header"><div><span className="eyebrow">Клиентская аналитика</span><h1>Сегменты</h1><p>Группы клиентов, рассчитанные моделью сегментации.</p></div></div>
    {loading && <div className="page-state">Загрузка сегментов…</div>}
    {error && <div className="page-state page-state--error">{error}</div>}
    {!loading && !error && <div className="data-table-wrap"><table className="data-table"><thead><tr><th>Сегмент</th><th>Клиенты</th><th>С историей</th><th>Медианные траты / месяц</th><th>Медианный доход / год</th></tr></thead><tbody>{items.map((item) => <tr key={item.segment_id}><td><strong>Сегмент {item.segment_id}</strong></td><td>{item.clients}</td><td>{item.clients_with_history}</td><td>{rub.format(item.median_monthly_spend_2024_rub)} ₽</td><td>{rub.format(item.median_annual_income_rub)} ₽</td></tr>)}</tbody></table></div>}
  </section>
}
