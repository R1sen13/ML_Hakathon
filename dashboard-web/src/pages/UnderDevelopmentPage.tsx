export function UnderDevelopmentPage() {
  const pageTitles: Record<string, string> = {
    '/segments': 'Сегменты',
    '/campaign-effect': 'Эффект акций',
    '/models': 'Модели',
    '/recommendations': 'Рекомендации',
  }

  const title = pageTitles[window.location.pathname] ?? 'Раздел'

  return (
    <div className="dashboard-shell">
      <section className="page-container under-development-card">
        <p className="eyebrow">Раздел в разработке</p>
        <h1>{title}</h1>
        <p>Здесь появится содержимое раздела после подключения методов backend.</p>
      </section>
    </div>
  )
}
