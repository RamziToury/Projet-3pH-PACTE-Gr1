import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  Bar, CartesianGrid, ComposedChart, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { api, useApi } from '../api'
import { BadgeAction, Chargement, JaugeHumidite, Onglets, Panneau, Risque, Statut } from '../components/ui'
import { CAPTEURS, dateCourte, dateHeure, nb, parJour } from '../format'

const PERIODES = [['24', '24 h'], ['168', '7 j'], ['720', '30 j'], ['4000', 'Saison']]

const axeX = (heures, data) => ({
  dataKey: 'horodatage',
  tickFormatter: (v) => (Number(heures) <= 24 ? `${new Date(v).getHours()}h` : dateCourte(v)),
  // Au-delà de 24 h : une graduation par jour, à minuit
  ticks: Number(heures) <= 24 ? undefined : (data || []).map((d) => d.horodatage).filter((h) => h.endsWith('T00:00:00')),
  minTickGap: 30,
  tickLine: false,
  axisLine: { stroke: '#dcdedb' },
})

function Seuils({ p, onSave }) {
  const [bas, setBas] = useState(p.seuil_humidite)
  const [haut, setHaut] = useState(p.seuil_haut)
  const [msg, setMsg] = useState(null)
  useEffect(() => { setBas(p.seuil_humidite); setHaut(p.seuil_haut) }, [p.id]) // eslint-disable-line
  const enregistrer = async (e) => {
    e.preventDefault()
    try {
      await api(`/parcelles/${p.id}/seuils`, { method: 'PATCH', body: { seuil_humidite: Number(bas), seuil_haut: Number(haut) } })
      setMsg('Seuils enregistrés, recommandation recalculée.')
      onSave()
    } catch (err) { setMsg(err.message) }
  }
  return (
    <form onSubmit={enregistrer} className="space-y-3 text-sm">
      <label className="flex items-center justify-between gap-3">
        <span>Seuil d’irrigation</span>
        <span className="flex items-center gap-1"><input type="number" step="0.1" value={bas} onChange={(e) => setBas(e.target.value)} className="num w-20 border border-trait px-2 py-1 text-right" /> <span className="num text-xs text-gris">%vol</span></span>
      </label>
      <label className="flex items-center justify-between gap-3">
        <span>Seuil haut (cible)</span>
        <span className="flex items-center gap-1"><input type="number" step="0.1" value={haut} onChange={(e) => setHaut(e.target.value)} className="num w-20 border border-trait px-2 py-1 text-right" /> <span className="num text-xs text-gris">%vol</span></span>
      </label>
      <div className="flex items-center justify-between">
        <span className="text-xs text-gris">Seuil critique = seuil − 10 % ({nb(bas * 0.9)})</span>
        <button className="bg-encre px-3 py-1.5 text-xs text-white hover:bg-encre/85">Enregistrer</button>
      </div>
      {msg && <div className="text-xs text-gris">{msg}</div>}
    </form>
  )
}

export default function Parcelle() {
  const { id } = useParams()
  const nav = useNavigate()
  const [heures, setHeures] = useState('168')
  const { donnees: toutes } = useApi('/parcelles', 0)
  const { donnees: p, erreur, recharger } = useApi(`/parcelles/${id}`)
  const { donnees: series } = useApi(`/parcelles/${id}/mesures?heures=${heures}`, 4000)
  const { donnees: recos } = useApi(`/parcelles/${id}/recommandations?limite=12`, 4000)
  if (!p) return <Chargement erreur={erreur} />

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-4">
          <Onglets options={(toutes || []).map((x) => [String(x.id), x.code])} valeur={String(p.id)} onChange={(v) => nav(`/parcelles/${v}`)} />
          <div>
            <h1 className="text-lg font-semibold">{p.nom} · {p.culture}</h1>
            <p className="text-xs text-gris">{p.strategie} · {p.methode_irrigation} · {p.type_sol} · {nb(p.surface_ha)} ha</p>
          </div>
        </div>
        <Onglets options={PERIODES} valeur={heures} onChange={setHeures} />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Panneau titre="État actuel" className="lg:col-span-1">
          <div className="mb-2 flex items-baseline justify-between">
            <span><span className="num text-3xl">{nb(p.humidite_sol)}</span> <span className="num text-xs text-gris">%vol</span></span>
            <Statut statut={p.statut} />
          </div>
          <JaugeHumidite valeur={p.humidite_sol} critique={p.seuil_critique} seuil={p.seuil_humidite} haut={p.seuil_haut} />
          <div className="mt-3 grid grid-cols-2 gap-3 border-t border-trait pt-3 text-sm">
            <div><div className="etiquette">Température</div><div className="num">{nb(p.temperature_air)} °C</div></div>
            <div><div className="etiquette">Humidité air</div><div className="num">{nb(p.humidite_air, 0)} %</div></div>
            <div><div className="etiquette">Pluie 24 h</div><div className="num">{nb(p.pluie_24h)} mm</div></div>
            <div><div className="etiquette">Eau apportée</div><div className="num">{nb(p.eau_apportee_mm, 0)} mm</div></div>
          </div>
          <div className="mt-3 border-t border-trait pt-3">
            <div className="etiquette mb-1">Recommandation</div>
            <div className="flex items-center justify-between">
              <BadgeAction action={p.recommandation?.action} />
              {p.recommandation?.dose_mm > 0 && <span className="num text-eau">{nb(p.recommandation.dose_mm, 0)} mm</span>}
            </div>
            <p className="mt-1 text-xs leading-relaxed text-gris">{p.recommandation?.justification}</p>
          </div>
          <div className="mt-3 flex items-center justify-between border-t border-trait pt-3 text-sm">
            <span className="text-gris">Risque de stress 48 h (IA)</span>
            <Risque risque={p.risque_stress} />
          </div>
        </Panneau>

        <Panneau titre="Humidité du sol (%vol)" className="lg:col-span-2"
          droite={<span className="num text-[11px] text-gris">— seuil haut · seuil · critique</span>}>
          <div className="h-72">
            <ResponsiveContainer>
              <ComposedChart data={series || []} margin={{ top: 5, right: 10, left: -15, bottom: 0 }}>
                <CartesianGrid stroke="#eceeeb" vertical={false} />
                <XAxis {...axeX(heures, series)} />
                <YAxis yAxisId="h" domain={[18, 38]} tickLine={false} axisLine={false} />
                <YAxis yAxisId="i" orientation="right" hide domain={[0, 120]} />
                <Tooltip labelFormatter={dateHeure} formatter={(v, n) => [nb(v), n]} />
                <ReferenceLine yAxisId="h" y={p.seuil_haut} stroke="#2563a8" strokeDasharray="4 4" />
                <ReferenceLine yAxisId="h" y={p.seuil_humidite} stroke="#b7791f" strokeDasharray="4 4" />
                <ReferenceLine yAxisId="h" y={p.seuil_critique} stroke="#b42318" strokeDasharray="4 4" />
                <Bar yAxisId="i" dataKey="irrigation" name="Irrigation (mm)" fill="#2563a8" fillOpacity={0.35} barSize={4} />
                <Line yAxisId="h" type="monotone" dataKey="humidite_sol" name="Humidité sol" stroke="#1b1f1d" strokeWidth={1.6} dot={false} isAnimationActive={false} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </Panneau>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panneau titre="Température et humidité de l’air">
          <div className="h-56">
            <ResponsiveContainer>
              <LineChart data={series || []} margin={{ top: 5, right: 0, left: -15, bottom: 0 }}>
                <CartesianGrid stroke="#eceeeb" vertical={false} />
                <XAxis {...axeX(heures, series)} />
                <YAxis yAxisId="t" tickLine={false} axisLine={false} />
                <YAxis yAxisId="hr" orientation="right" domain={[0, 100]} tickLine={false} axisLine={false} />
                <Tooltip labelFormatter={dateHeure} formatter={(v, n) => [nb(v), n]} />
                <Legend iconType="plainline" wrapperStyle={{ fontSize: 12 }} />
                <ReferenceLine yAxisId="t" y={35} stroke="#b42318" strokeDasharray="4 4" />
                <Line yAxisId="t" dataKey="temperature_air" name="Température (°C)" stroke="#b42318" strokeWidth={1.4} dot={false} isAnimationActive={false} />
                <Line yAxisId="hr" dataKey="humidite_air" name="Humidité air (%)" stroke="#6b706c" strokeWidth={1.2} dot={false} isAnimationActive={false} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Panneau>
        <Panneau titre={Number(heures) <= 24 ? 'Pluie et irrigation (mm/h)' : 'Pluie et irrigation (mm/jour)'}>
          <div className="h-56">
            <ResponsiveContainer>
              <ComposedChart data={Number(heures) <= 24 ? series || [] : parJour(series)} margin={{ top: 5, right: 0, left: -15, bottom: 0 }}>
                <CartesianGrid stroke="#eceeeb" vertical={false} />
                <XAxis {...axeX(heures, Number(heures) <= 24 ? series : parJour(series))} />
                <YAxis tickLine={false} axisLine={false} />
                <Tooltip labelFormatter={dateHeure} formatter={(v, n) => [nb(v), n]} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                <Bar dataKey="pluie" name="Pluie" fill="#86a9d6" isAnimationActive={false} />
                <Bar dataKey="irrigation" name="Irrigation" fill="#2563a8" isAnimationActive={false} />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </Panneau>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Panneau titre="Historique des recommandations" className="lg:col-span-2">
          <table className="w-full text-sm">
            <tbody>
              {(recos || []).map((r) => (
                <tr key={r.id} className="border-t border-trait first:border-t-0 align-top">
                  <td className="num whitespace-nowrap py-2 pr-4 text-xs text-gris">{dateHeure(r.date)}</td>
                  <td className="whitespace-nowrap py-2 pr-4"><BadgeAction action={r.action} /></td>
                  <td className="py-2 text-xs text-gris">{r.justification}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panneau>
        <div className="space-y-4">
          <Panneau titre="Seuils d’irrigation"><Seuils p={p} onSave={recharger} /></Panneau>
          <Panneau titre="Capteurs">
            <ul className="space-y-2 text-sm">
              {p.capteurs.map((c) => (
                <li key={c.id} className="flex items-center justify-between gap-2">
                  <span>{CAPTEURS[c.type]}</span>
                  <span className={`num text-xs ${c.statut === 'ok' ? 'text-vert' : c.statut === 'suspect' ? 'text-ambre' : 'text-rouge'}`}>
                    {c.statut === 'hors_service' ? 'hors service' : c.statut}
                  </span>
                </li>
              ))}
            </ul>
          </Panneau>
        </div>
      </div>
    </div>
  )
}
