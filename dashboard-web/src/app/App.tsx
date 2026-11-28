import { useEffect, useState } from 'react'
import { MainPage } from '../pages/MainPage'
import { OverviewPage } from '../pages/OverviewPage'
import { UnderDevelopmentPage } from '../pages/UnderDevelopmentPage'
import { SegmentsPage } from '../pages/SegmentsPage'
import { CampaignEffectPage } from '../pages/CampaignEffectPage'
import { RecommendationsPage } from '../pages/RecommendationsPage'

export function App() {
  const initialPath = window.location.pathname === '/' ? '/main' : window.location.pathname
  const [path, setPath] = useState(initialPath)

  useEffect(() => {
    if (window.location.pathname === '/') window.history.replaceState({}, '', '/main')
    const handlePopState = () => setPath(window.location.pathname)
    window.addEventListener('popstate', handlePopState)
    return () => window.removeEventListener('popstate', handlePopState)
  }, [])

  return (
    <MainPage onNavigate={setPath}>
      {path === '/main' || path === '/' ? <OverviewPage /> : path === '/segments' ? <SegmentsPage /> : path === '/campaign-effect' ? <CampaignEffectPage /> : path === '/recommendations' ? <RecommendationsPage /> : <UnderDevelopmentPage />}
    </MainPage>
  )
}
