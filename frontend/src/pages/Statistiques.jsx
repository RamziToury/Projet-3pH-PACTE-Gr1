import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { useApi } from '../api'
import { Chargement, Panneau } from '../components/ui'
import { nb } from '../format'

export default function Statistiques() {
  const { donnees: s, erreur } = useApi('/statistiques', 5000)
  if (!s) return <Chargement erreur={erreur} />
  const data = s.parcelles.map((p) => ({
    ...p, nom: `${p.code} · ${p.strategie}`,
    irriguer: p.recommandations.irriguer || 0, reporter: p.recommandations.reporter || 0, aucune: p.recommandations.aucune || 0,
  }))
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-lg font-semibold">Statistiques de la saison</h1>
        <p className="text-sm text-gris">{s.jours_ecoules} jours rejoués · comparaison des stratégies d’irrigation (pleine vs déficitaire)</p>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Panneau titre="Eau reçue par champ (mm)">
          <div className="h-64">
            <ResponsiveContainer>
              <BarChart data={data} margin={{ top: 5, right: 0, left: -10, bottom: 0 }}>
                <CartesianGrid stroke="#eceeeb" vertical={false} />
                <XAxis dataKey="code" tickLine={false} axisLine={{ stroke: '#dcdedb' }} />
                <YAxis tickLine={false} axisLine={false} />
                <Tooltip formatter={(v, n) => [`${nb(v, 0)} mm`, n]} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="eau_apportee_mm" name="Irrigation" stackId="e" fill="#2563a8" />
                <Bar dataKey="pluie_mm" name="Pluie" stackId="e" fill="#86a9d6" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panneau>
        <Panneau titre="Temps passé sous le seuil d’irrigation (%)">
          <div className="h-64">
            <ResponsiveContainer>
              <BarChart data={data} margin={{ top: 5, right: 0, left: -10, bottom: 0 }}>
                <CartesianGrid stroke="#eceeeb" vertical={false} />
                <XAxis dataKey="code" tickLine={false} axisLine={{ stroke: '#dcdedb' }} />
                <YAxis domain={[0, 100]} tickLine={false} axisLine={false} />
                <Tooltip formatter={(v) => `${nb(v)} %`} />
                <Bar dataKey="temps_sous_seuil_pct" name="Sous le seuil" fill="#b7791f" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Panneau>
      </div>
      <Panneau titre="Récapitulatif par champ">
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="etiquette text-right">
                <th className="pb-2 text-left font-normal">Champ</th><th className="pb-2 text-left font-normal">Stratégie</th>
                <th className="pb-2 font-normal">Irrigations</th><th className="pb-2 font-normal">Eau (mm)</th><th className="pb-2 font-normal">Volume (m³)</th>
                <th className="pb-2 font-normal">Pluie (mm)</th><th className="pb-2 font-normal">Humidité moy.</th><th className="pb-2 font-normal">Sous seuil</th>
                <th className="pb-2 font-normal">Alertes</th><th className="pb-2 font-normal">Reco. irriguer</th>
              </tr>
            </thead>
            <tbody className="num text-right">
              {data.map((p) => (
                <tr key={p.code} className="border-t border-trait">
                  <td className="py-2 text-left">{p.code} <span className="font-sans text-xs text-gris">{p.culture}</span></td>
                  <td className="py-2 text-left font-sans text-xs">{p.strategie}</td>
                  <td>{p.nb_irrigations}</td><td>{nb(p.eau_apportee_mm, 0)}</td><td>{nb(p.volume_m3, 0)}</td>
                  <td>{nb(p.pluie_mm, 0)}</td><td>{nb(p.humidite_moyenne)}</td><td>{nb(p.temps_sous_seuil_pct)} %</td>
                  <td>{p.nb_alertes}</td><td>{p.irriguer}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="mt-3 text-xs text-gris">Volume = dose (mm) × surface (ha) × 10. {s.nb_mesures_rejetees} mesure(s) hors plage physique ont été ignorées par le contrôle qualité.</p>
      </Panneau>
    </div>
  )
}
