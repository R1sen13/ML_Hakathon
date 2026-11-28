import { budget, monthly_spend, segment_stats, segment_offers } from '../../../ml_model/delivery/chart_data.json'

const number = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 0 })
const decimal = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 1 })
const rub = (value: number) => `${number.format(value)} ₽`

function MonthlySpend() {
  const rows = monthly_spend
  if (!rows.length) return <p>Нет данных о расходах</p>
  const amounts = rows.map(row => row.spend_rub / 1e6)
  const step = Math.max(1, Math.ceil(Math.max(...amounts) / 4 / 5) * 5)
  const x = (index: number) => 37 + index * 451 / Math.max(rows.length - 1, 1)
  const y = (amount: number) => 158 - amount / (4 * step) * 140
  const line = amounts.map((amount, i) => `${x(i)},${y(amount)}`).join(' ')
  const months = rows.map(row => new Intl.DateTimeFormat('ru', { month: 'short', timeZone: 'UTC' }).format(new Date(row.month + '-01T00:00:00Z')).replace('.', ''))
  return <svg className="trend" viewBox="0 0 510 188" role="img" aria-label={rows.map((r,i) => `${months[i]} — ${rub(r.spend_rub)}`).join(', ')}>
    <defs><linearGradient id="spend-fill" x2="0" y2="1" gradientUnits="objectBoundingBox"><stop stopColor="#ffdd2d" stopOpacity=".42"/><stop offset="1" stopColor="#ffdd2d" stopOpacity=".03"/></linearGradient></defs>
    {[0,1,2,3,4].map(tick => <g key={tick}><path d={`M37 ${y(tick*step)}h451`} stroke="#e9eaec"/><text x="26" y={y(tick*step)+4} textAnchor="end">{tick*step}</text></g>)}
    <polygon points={`37,158 ${line} ${x(rows.length-1)},158`} fill="url(#spend-fill)"/>
    <polyline points={line} fill="none" stroke="#c39a00" strokeWidth="3" strokeLinejoin="round"/>
    {rows.map((r,i) => <g key={r.month}><circle cx={x(i)} cy={y(amounts[i])} r="3.5" fill="#ffdd2d" stroke="#977300"><title>{months[i]} · {rub(r.spend_rub)}</title></circle>{(i % 2 === 0 || i === rows.length-1) && <text x={x(i)} y="181" textAnchor="middle">{months[i]}</text>}</g>)}
  </svg>
}

type Props = { segment: string; category: string; rate: string }

export function DeliveryCharts({ segment, category, rate }: Props) {
  const selected = segment_offers.filter(row =>
    (segment === 'Все' || segment === `Сегмент ${row.segment_id}`) &&
    (category === 'Все' || category === row.name) &&
    (rate === 'Все' || rate === `${row.rate_pct}%`)
  )
  const used = budget.budget_used_pct
  return <>
    <div className="chart-grid">
      <section className="panel"><h2>Расходы по месяцам</h2><p className="caption">Все клиенты · {monthly_spend[0]?.month.slice(0,4)} год · млн ₽</p><MonthlySpend/></section>
      <section className="panel"><h2>Клиенты по сегментам</h2><p className="caption">{number.format(budget.clients)} клиентов в итоговой выборке</p>
        <ul className="segment-bars">{segment_stats.map(s => <li key={s.segment_id}><span>Сегмент {s.segment_id}</span><span className="bar-track"><i style={{width: `${100*s.clients/Math.max(1,...segment_stats.map(row => row.clients))}%`}}/></span><b>{number.format(s.clients)}</b></li>)}</ul>
      </section>
      <section className="panel budget-panel"><h2>Использование бюджета</h2><p className="caption">Квартальный лимит по правилам чекера</p><div className="budget-body">
        <div className="budget-ring" style={{background: `conic-gradient(#ffdd2d 0 ${used}%, #e9eaed ${used}% 100%)`}}><strong>{decimal.format(used)}%</strong></div>
        <dl>{[['Лимит',budget.budget_limit_rub],['Расход',budget.budget_spent_rub],['Остаток',budget.budget_remaining_rub]].map(([label,value]) => <div key={label}><dt>{label}</dt><dd>{rub(Number(value))}</dd></div>)}</dl>
      </div></section>
      <section className="panel"><h2>Предложения по сегментам</h2><p className="caption">Прогноз прироста оборота за квартал</p>
        <table className="offers"><thead><tr><th>Сегмент</th><th>Категория</th><th>Ставка</th><th>Прирост</th></tr></thead><tbody>{selected.map(row => <tr key={`${row.segment_id}-${row.category_id}`}><td>{row.segment_id}</td><td>{row.name}</td><td><span>{row.rate_pct}%</span></td><td>{rub(row.estimated_uplift_rub_quarter)}</td></tr>)}</tbody></table>
        {!selected.length && <p className="caption">Для выбранных фильтров предложений нет.</p>}
      </section>
    </div>
  </>
}
