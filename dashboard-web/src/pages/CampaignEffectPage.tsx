import { useEffect, useState } from 'react'
import { getCategories, getEffects, type Category, type Effect } from '../api/dashboard'

export function CampaignEffectPage() {
  const [categories, setCategories] = useState<Category[]>([])
  const [items, setItems] = useState<Effect[]>([])
  const [categoryId, setCategoryId] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  useEffect(() => { Promise.all([getCategories(), getEffects()]).then(([cats, effects]) => { setCategories(cats.items); setItems(effects.items) }).catch(() => setError('Не удалось загрузить эффект акций')).finally(() => setLoading(false)) }, [])
  const visible = categoryId ? items.filter((item) => item.category_id === Number(categoryId)) : items
  return <section className="data-page"><div className="data-page__header"><div><span className="eyebrow">Оценка сценариев</span><h1>Эффект акций</h1><p>Сравнение ставок кэшбэка по сегментам и категориям.</p></div><select className="data-filter" value={categoryId} onChange={(event) => setCategoryId(event.target.value)}><option value="">Все категории</option>{categories.map((category) => <option key={category.category_id} value={category.category_id}>{category.name}</option>)}</select></div>
    {loading && <div className="page-state">Загрузка эффектов…</div>}{error && <div className="page-state page-state--error">{error}</div>}
    {!loading && !error && <div className="data-table-wrap"><table className="data-table"><thead><tr><th>Сегмент</th><th>Категория</th><th>Ставка</th><th>Uplift</th><th>Прибыль / S0</th><th>Надёжность</th></tr></thead><tbody>{visible.map((item, index) => <tr key={`${item.segment_id}-${item.category_id}-${item.rate_pct}-${index}`}><td>Сегмент {item.segment_id}</td><td>{categories.find((category) => category.category_id === item.category_id)?.name ?? `Категория ${item.category_id}`}</td><td><span className="data-pill">{item.rate_pct}%</span></td><td>{(item.uplift_per_s0 * 100).toFixed(1)}%</td><td className={item.profit_per_s0 >= 0 ? 'value-positive' : 'value-negative'}>{item.profit_per_s0.toFixed(2)}</td><td>{Math.round(item.reliability * 100)}%</td></tr>)}</tbody></table></div>}
  </section>
}
