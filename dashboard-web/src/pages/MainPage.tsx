import { useEffect, useState, type ReactNode } from 'react'

type NavButtonProps = { label: string; path: string; isActive: boolean; isCollapsed: boolean; onClick: (path: string) => void }
type MainPageProps = { children: ReactNode; onNavigate: (path: string) => void }

const navigation = [
  { label: 'Обзор', path: '/main' },
  { label: 'Сегменты', path: '/segments' },
  { label: 'Эффект акций', path: '/campaign-effect' },
  { label: 'Модели', path: '/models' },
  { label: 'Рекомендации', path: '/recommendations' },
]

function NavButton({ label, path, isActive, isCollapsed, onClick }: NavButtonProps) {
  return (
    <button className={`nav-item ${isActive ? 'nav-item--active' : ''}`} onClick={() => onClick(path)} title={isCollapsed ? label : undefined}>
      <span className="nav-marker" aria-hidden="true" />
      <span className="nav-label">{label}</span>
    </button>
  )
}

export function MainPage({ children, onNavigate }: MainPageProps) {
  const [isCollapsed, setIsCollapsed] = useState(false)
  const [currentPath, setCurrentPath] = useState(window.location.pathname)

  useEffect(() => {
    const handlePopState = () => setCurrentPath(window.location.pathname)
    window.addEventListener('popstate', handlePopState)
    return () => window.removeEventListener('popstate', handlePopState)
  }, [])

  function navigate(path: string) {
    window.history.pushState({}, '', path)
    setCurrentPath(path)
    onNavigate(path)
  }

  return (
    <div className="main-layout">
      <aside className={`sidebar ${isCollapsed ? 'sidebar--collapsed' : ''}`}>
        <div className="sidebar-brand">
          <span className="brand-name">Дашборд</span>
          <button className="sidebar-toggle" onClick={() => setIsCollapsed((collapsed) => !collapsed)} aria-label={isCollapsed ? 'Развернуть меню' : 'Свернуть меню'} title={isCollapsed ? 'Развернуть меню' : 'Свернуть меню'}>
            <span>{isCollapsed ? '›' : '‹'}</span>
          </button>
        </div>
        <nav className="sidebar-nav" aria-label="Основная навигация">
          {navigation.map((item) => <NavButton key={item.path} {...item} isActive={currentPath === item.path} isCollapsed={isCollapsed} onClick={navigate} />)}
        </nav>
      </aside>
      <main className="main-content">{children}</main>
    </div>
  )
}
