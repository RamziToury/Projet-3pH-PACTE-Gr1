import { useMemo, useState } from 'react'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from 'recharts'
import { useApi } from '../api'
import { Chargement, Onglets, Panneau } from '../components/ui'
import { COULEURS_CHAMPS, dateCourte, nb } from '../format'

export default function Historique() {
  const { donnees, erreur } = useApi('/historique/rendements', 0)
  const { donnees: irrig } = useApi('/historique/irrigations', 5000)
  const [culture, setCulture] = useState('Maïs')
  const filtre = useMemo(() => (donnees || []).filter((r) => r.culture === culture), [donnees, culture])
  const parSaison = useMemo(() => {
    const m = {}
    filtre.forEach((r) => { (m[r.saison] ||= { saison: r.saison })[r.champ] = r.rendement_t_ha })
    return Object.values(m)
  }, [filtre])
  if (!donnees) return <Chargement erreur={erreur} />
  const cultures = [...new Set(donnees.map((r) => r.culture))]
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold">Historique des saisons</h1>
          <p className="text-sm text-gris">{donnees.length} saisons × champ (1990–2024) · jeu d’entraînement des modèles d’IA</p>
        </div>
        <Onglets options={cultures.map((c) => [c, c])} valeur={culture} onChange={setCulture} />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Panneau titre={`Rendement ${culture.toLowerCase()} par saison (t/ha)`}>
          <div className="h-64">
            <ResponsiveContainer>
              <LineChart data={parSaison} margin={{ top: 5, right: 5, left: -15, bottom: 0 }}>
                <CartesianGrid stroke="#eceeeb" vertical={false} />
                <XAxis dataKey="saison" tickLine={false} axisLine={{ stroke: '#dcdedb' }} />
                <YAxis tickLine={false} axisLine={false} />
                <Tooltip formatter={(v, n) => [`${nb(v, 2)} t/ha`, n]} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                {['NE', 'SE', 'NW', 'SW'].map((c) => (
                  <Line key={c} dataKey={c} stroke={COULEURS_CHAMPS[c]} strokeWidth={1.5} dot={{ r: 2.5 }} connectNulls isAnimationActive={false} />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Panneau>
        <Panneau titre="Irrigation saisonnière vs rendement">
          <div className="h-64">
            <ResponsiveContainer>
              <ScatterChart margin={{ top: 5, right: 5, left: -15, bottom: 0 }}>
                <CartesianGrid stroke="#eceeeb" />
                <XAxis type="number" dataKey="irrigation_mm" name="Irrigation" unit=" mm" tickLine={false} axisLine={{ stroke: '#dcdedb' }} />
                <YAxis type="number" dataKey="rendement_t_ha" name="Rendement" unit=" t" tickLine={false} axisLine={false} />
                <ZAxis range={[30, 30]} />
                <Tooltip formatter={(v, n) => [nb(v, 1), n]} />
                {['NE', 'SE', 'NW', 'SW'].map((c) => (
                  <Scatter key={c} name={c} data={filtre.filter((r) => r.champ === c)} fill={COULEURS_CHAMPS[c]} isAnimationActive={false} />
                ))}
                <Legend wrapperStyle={{ fontSize: 12 }} />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </Panneau>
      </div>
      <Panneau titre="Irrigations de la saison en cours">
        {!irrig?.length ? <div className="text-sm text-gris">Aucune irrigation enregistrée pour l’instant.</div> : (
          <div className="max-h-80 overflow-y-auto">
            <table className="w-full text-sm">
              <thead className="sticky top-0 bg-white"><tr className="etiquette text-left"><th className="pb-2 font-normal">Date</th><th className="pb-2 font-normal">Champ</th><th className="pb-2 font-normal">Méthode</th><th className="pb-2 text-right font-normal">Dose</th></tr></thead>
              <tbody>
                {irrig.map((i, k) => (
                  <tr key={k} className="border-t border-trait">
                    <td className="num py-1.5 text-xs">{dateCourte(i.date)}</td><td className="num">{i.champ}</td>
                    <td className="text-xs text-gris">{i.methode}</td><td className="num text-right text-eau">{nb(i.dose_mm, 0)} mm</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panneau>
    </div>
  )
}
