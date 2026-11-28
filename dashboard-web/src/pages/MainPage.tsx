import { useEffect, useState, type ReactNode } from 'react'

type NavButtonProps = { label: string; path: string; isActive: boolean; isCollapsed: boolean; onClick: (path: string) => void }
type MainPageProps = { children: ReactNode; onNavigate: (path: string) => void }

const icons: Record<string, string> = {
  '/main': 'M3 10l9-7 9 7v10h-6v-6H9v6H3z',
  '/segments': 'M9 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zm-7 8a7 7 0 0 1 14 0m0-15a4 4 0 0 1 0 7m2 3a6 6 0 0 1 4 5',
  '/campaign-effect': 'M3 18l6-7 4 3 8-10m-6 0h6v6',
  '/models': 'M2 8l10-5 10 5-10 5zm0 5 10 5 10-5M2 18l10 5 10-5',
  '/recommendations': 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zm0 5a4 4 0 1 0 0 8 4 4 0 0 0 0-8z',
}

const navigation = [
  { label: 'Обзор', path: '/main' },
  { label: 'Сегменты', path: '/segments' },
  { label: 'Эффект акций', path: '/campaign-effect' },
  { label: 'Модели', path: '/models' },
  { label: 'Рекомендации', path: '/recommendations' },
]

function NavButton({ label, path, isActive, isCollapsed, onClick }: NavButtonProps) {
  return (
    <button className={`nav-item ${isActive ? 'nav-item--active' : ''}`} aria-label={label} aria-current={isActive ? 'page' : undefined} onClick={() => onClick(path)} title={isCollapsed ? label : undefined}>
      <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round" strokeLinecap="round" aria-hidden="true"><path d={icons[path]} /></svg>
      <span className="nav-label">{label}</span>
    </button>
  )
}

export function MainPage({ children, onNavigate }: MainPageProps) {
  const [isCollapsed, setIsCollapsed] = useState(false)
  const [currentPath, setCurrentPath] = useState(window.location.pathname === '/' ? '/main' : window.location.pathname)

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
          <span className="brand-name"><img src="/favicon.svg" alt="" width="30" height="30" />Cashback Lab</span>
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
