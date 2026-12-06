import { useState } from 'react'
import { api, useApi } from '../api'
import { Chargement, Gravite, Onglets, Panneau } from '../components/ui'
import { TYPES_ALERTE, dateHeure } from '../format'

const FILTRES = [['true', 'Actives'], ['', 'Toutes'], ['false', 'Résolues']]

export default function Alertes() {
  const [filtre, setFiltre] = useState('true')
  const [type, setType] = useState('')
  const { donnees, erreur, recharger } = useApi(`/alertes?limite=300${filtre ? `&actives=${filtre}` : ''}`)
  if (!donnees) return <Chargement erreur={erreur} />
  const liste = donnees.filter((a) => !type || a.type === type)
  const acquitter = async (id) => { await api(`/alertes/${id}/acquitter`, { method: 'POST' }); recharger() }
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-lg font-semibold">Alertes</h1>
        <div className="flex flex-wrap gap-2">
          <Onglets options={[['', 'Tous types'], ...Object.entries(TYPES_ALERTE)]} valeur={type} onChange={setType} />
          <Onglets options={FILTRES} valeur={filtre} onChange={setFiltre} />
        </div>
      </div>
      <Panneau titre={`${liste.length} alerte(s)`}>
        {!liste.length ? <div className="text-sm text-gris">Aucune alerte pour ce filtre.</div> : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="etiquette text-left">
                  <th className="pb-2 font-normal">Date</th><th className="pb-2 font-normal">Champ</th><th className="pb-2 font-normal">Gravité</th>
                  <th className="pb-2 font-normal">Type</th><th className="pb-2 font-normal">Message</th><th className="pb-2 font-normal">État</th><th />
                </tr>
              </thead>
              <tbody>
                {liste.map((a) => (
                  <tr key={a.id} className={`border-t border-trait ${a.acquittee ? 'opacity-55' : ''}`}>
                    <td className="num whitespace-nowrap py-2 pr-3 text-xs">{dateHeure(a.date)}</td>
                    <td className="num py-2 pr-3">{a.parcelle}</td>
                    <td className="py-2 pr-3"><Gravite gravite={a.gravite} /></td>
                    <td className="whitespace-nowrap py-2 pr-3 font-medium">{TYPES_ALERTE[a.type]}</td>
                    <td className="py-2 pr-3 text-xs text-gris">{a.message}</td>
                    <td className="whitespace-nowrap py-2 pr-3 text-xs">
                      {a.active ? <span className="text-rouge">active</span> : <span className="text-gris">résolue {dateHeure(a.resolue_le)}</span>}
                    </td>
                    <td className="py-2 text-right">
                      {a.acquittee ? <span className="text-xs text-gris">acquittée</span>
                        : <button onClick={() => acquitter(a.id)} className="border border-trait px-2 py-0.5 text-xs hover:border-encre">Acquitter</button>}
                    </td>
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
