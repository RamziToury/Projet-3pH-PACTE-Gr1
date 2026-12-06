import { NavLink, Route, Routes, useLocation } from 'react-router-dom'
import { useApi } from './api'
import { dateHeure } from './format'
import Accueil from './pages/Accueil'
import Parcelle from './pages/Parcelle'
import Alertes from './pages/Alertes'
import Statistiques from './pages/Statistiques'
import Historique from './pages/Historique'
import ModelesIA from './pages/ModelesIA'

const NAV = [
  ['/', 'Accueil'],
  ['/parcelles/1', 'Tableau de bord'],
  ['/alertes', 'Alertes'],
  ['/statistiques', 'Statistiques'],
  ['/historique', 'Historique'],
  ['/ia', 'Modèles IA'],
]

function Horloge() {
  const { donnees, erreur } = useApi('/simulation', 2000)
  const enDirect = !erreur && donnees?.maintenant
  return (
    <div className="flex items-center gap-2 text-xs">
      <span className={`h-1.5 w-1.5 rounded-full ${enDirect ? 'bg-vert animate-pulse' : 'bg-rouge'}`} />
      <span className="etiquette">{erreur ? 'API hors ligne' : 'Date simulée'}</span>
      <span className="num text-encre">{dateHeure(donnees?.maintenant)}</span>
    </div>
  )
}

export default function App() {
  const { pathname } = useLocation()
  return (
    <div className="min-h-screen">
      <header className="border-b border-trait bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-5 py-3">
          <div className="flex items-baseline gap-3">
            <span className="num text-sm font-semibold tracking-tight">AGRIPRÉCISION</span>
            <span className="text-xs text-gris">USDA-ARS Bushland · 4 champs · prototype S1</span>
          </div>
          <Horloge />
        </div>
        <nav className="mx-auto flex max-w-7xl gap-1 overflow-x-auto px-3">
          {NAV.map(([to, l]) => (
            <NavLink key={to} to={to} end={to === '/'}
              className={({ isActive }) => {
                const actif = isActive || (to.startsWith('/parcelles') && pathname.startsWith('/parcelles'))
                return `whitespace-nowrap border-b-2 px-2.5 py-2 text-sm ${actif ? 'border-encre text-encre' : 'border-transparent text-gris hover:text-encre'}`
              }}>
              {l}
            </NavLink>
          ))}
        </nav>
      </header>
      <main className="mx-auto max-w-7xl px-5 py-6">
        <Routes>
          <Route path="/" element={<Accueil />} />
          <Route path="/parcelles/:id" element={<Parcelle />} />
          <Route path="/alertes" element={<Alertes />} />
          <Route path="/statistiques" element={<Statistiques />} />
          <Route path="/historique" element={<Historique />} />
          <Route path="/ia" element={<ModelesIA />} />
        </Routes>
      </main>
    </div>
  )
}
