import { Link } from 'react-router-dom'
import { useApi } from '../api'
import { BadgeAction, Chargement, Gravite, JaugeHumidite, Kpi, Panneau, Risque, Statut } from '../components/ui'
import { TYPES_ALERTE, dateCourte, dateHeure, nb } from '../format'

function CarteParcelle({ p }) {
  return (
    <Link to={`/parcelles/${p.id}`} className="block border border-trait bg-white transition-colors hover:border-encre/40">
      <div className="flex items-start justify-between border-b border-trait px-4 py-3">
        <div>
          <div className="flex items-baseline gap-2">
            <span className="num text-lg font-semibold">{p.code}</span>
            <span className="text-sm">{p.culture}</span>
          </div>
          <div className="text-xs text-gris">{p.strategie} · {p.methode_irrigation} · {nb(p.surface_ha)} ha</div>
        </div>
        <Statut statut={p.statut} />
      </div>
      <div className="space-y-4 px-4 py-4">
        <div>
          <div className="mb-1.5 flex items-baseline justify-between">
            <span className="etiquette">Humidité du sol</span>
            <span><span className="num text-2xl">{nb(p.humidite_sol)}</span> <span className="num text-xs text-gris">%vol</span></span>
          </div>
          <JaugeHumidite valeur={p.humidite_sol} critique={p.seuil_critique} seuil={p.seuil_humidite} haut={p.seuil_haut} />
        </div>
        <div className="grid grid-cols-3 gap-2 border-t border-trait pt-3">
          <div><div className="etiquette">Air</div><div className="num text-sm">{nb(p.temperature_air)} °C</div></div>
          <div><div className="etiquette">HR</div><div className="num text-sm">{nb(p.humidite_air, 0)} %</div></div>
          <div><div className="etiquette">Pluie 24 h</div><div className="num text-sm">{nb(p.pluie_24h)} mm</div></div>
        </div>
        <div className="border-t border-trait pt-3">
          <div className="flex items-center justify-between">
            <BadgeAction action={p.recommandation?.action} />
            {p.recommandation?.dose_mm > 0 && <span className="num text-sm text-eau">{nb(p.recommandation.dose_mm, 0)} mm</span>}
          </div>
          <p className="mt-1 text-xs leading-relaxed text-gris">{p.recommandation?.justification}</p>
        </div>
        <div className="flex items-center justify-between border-t border-trait pt-3 text-xs">
          <span className="text-gris">Risque de stress 48 h (IA)</span>
          <Risque risque={p.risque_stress} />
        </div>
        <div className="flex items-center justify-between text-xs">
          <span className="text-gris">Alertes actives</span>
          <span className={`num ${p.alertes_actives ? 'text-rouge' : 'text-gris'}`}>{p.alertes_actives}</span>
        </div>
      </div>
    </Link>
  )
}

function Meteo() {
  const { donnees } = useApi('/meteo', 10000)
  const sim = donnees?.simulee
  const reel = donnees?.reelle
  return (
    <Panneau titre="Prévisions météo" droite={<span className="etiquette">utilisées par les règles</span>}>
      {!sim ? <div className="text-sm text-gris">—</div> : (
        <>
          <table className="w-full text-sm">
            <thead><tr className="etiquette text-left"><th className="pb-2 font-normal">Jour</th><th className="pb-2 text-right font-normal">Max</th><th className="pb-2 text-right font-normal">Min</th><th className="pb-2 text-right font-normal">Pluie</th><th className="pb-2 text-right font-normal">ET0</th></tr></thead>
            <tbody className="num">
              {sim.jours.map((j) => (
                <tr key={j.date} className="border-t border-trait">
                  <td className="py-1.5 font-sans">{dateCourte(j.date)}</td>
                  <td className={`text-right ${j.tmax >= 35 ? 'text-rouge' : ''}`}>{nb(j.tmax)}°</td>
                  <td className="text-right text-gris">{nb(j.tmin)}°</td>
                  <td className="text-right text-eau">{nb(j.pluie_mm)}</td>
                  <td className="text-right text-gris">{nb(j.et0_mm)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <div className="mt-3 grid grid-cols-2 gap-2 border-t border-trait pt-3">
            <div><div className="etiquette">Pluie prévue 48 h</div><div className="num">{nb(sim.pluie_48h_mm)} mm</div></div>
            <div><div className="etiquette">Max prévu 48 h</div><div className={`num ${sim.tmax_48h >= 35 ? 'text-rouge' : ''}`}>{nb(sim.tmax_48h)} °C</div></div>
          </div>
        </>
      )}
      <div className="mt-4 border-t border-trait pt-3 text-xs text-gris">
        <span className="etiquette">Bushland aujourd’hui (Open-Meteo)</span>
        <div className="mt-1">
          {!reel || reel.indisponible ? 'API Open-Meteo injoignable : les règles utilisent la météo de la saison rejouée.'
            : <span className="num text-encre">{nb(reel.actuel?.temperature_2m)} °C · HR {nb(reel.actuel?.relative_humidity_2m, 0)} % · vent {nb(reel.actuel?.wind_speed_10m, 0)} km/h{reel.en_cache ? ' (cache)' : ''}</span>}
        </div>
      </div>
    </Panneau>
  )
}

function DernieresAlertes() {
  const { donnees } = useApi('/alertes?actives=true&limite=6')
  return (
    <Panneau titre="Alertes actives" droite={<Link to="/alertes" className="text-xs text-gris underline-offset-2 hover:underline">Tout voir</Link>}>
      {!donnees?.length ? <div className="text-sm text-gris">Aucune alerte active.</div> : (
        <ul className="space-y-3">
          {donnees.map((a) => (
            <li key={a.id} className="text-sm">
              <div className="flex items-center gap-2">
                <Gravite gravite={a.gravite} />
                <span className="num text-xs">{a.parcelle}</span>
                <span className="font-medium">{TYPES_ALERTE[a.type]}</span>
              </div>
              <div className="mt-0.5 text-xs text-gris">{a.message} · {dateHeure(a.date)}</div>
            </li>
          ))}
        </ul>
      )}
    </Panneau>
  )
}

export default function Accueil() {
  const { donnees: parcelles, erreur } = useApi('/parcelles')
  const { donnees: stats } = useApi('/statistiques', 5000)
  if (!parcelles) return <Chargement erreur={erreur} />
  const eau = stats?.parcelles.reduce((s, p) => s + p.volume_m3, 0)
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold">Exploitation de Bushland</h1>
          <p className="text-sm text-gris">Texas, climat semi-aride — transposable au contexte marocain</p>
        </div>
      </div>
      <div className="grid grid-cols-2 gap-y-4 border border-trait bg-white py-4 md:grid-cols-4">
        <Kpi libelle="Jour de saison" valeur={stats?.jours_ecoules ?? '—'} note={`depuis le ${dateCourte(stats?.debut_saison)}`} />
        <Kpi libelle="Alertes actives" valeur={stats?.alertes_actives ?? '—'} />
        <Kpi libelle="Eau apportée" valeur={nb(eau, 0)} unite="m³" note="4 champs, depuis le semis" />
        <Kpi libelle="Mesures reçues" valeur={nb(stats?.nb_mesures, 0)} note={`${stats?.nb_mesures_rejetees ?? 0} rejetées (hors plage)`} />
      </div>
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        {parcelles.map((p) => <CarteParcelle key={p.id} p={p} />)}
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Meteo />
        <DernieresAlertes />
      </div>
    </div>
  )
}
