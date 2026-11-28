import { useState } from 'react'
import { predict } from '../api/predictions'

export function DashboardPage() {
  const [result, setResult] = useState<string>('Результат появится здесь')

  async function handlePrediction() {
    try {
      const response = await predict({ amount: 1000 })
      setResult(response.result)
    } catch {
      setResult('Backend пока не подключён')
    }
  }

  return (
    <main className="page">
      <header className="header">
        <div>
          <p className="eyebrow">ML Dashboard</p>
          <h1>Анализ транзакций</h1>
        </div>
        <span className="status">MVP</span>
      </header>

      <section className="card">
        <h2>Предсказание</h2>
        <p>Здесь появится форма для отправки данных в ML-модель.</p>
        <button onClick={handlePrediction}>Проверить транзакцию</button>
        <output>{result}</output>
      </section>
    </main>
  )
}
