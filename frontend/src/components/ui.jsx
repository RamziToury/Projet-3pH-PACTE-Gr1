import { ACTIONS, GRAVITES, STATUTS, nb } from '../format'

export function Panneau({ titre, droite, children, className = '' }) {
  return (
    <section className={`border border-trait bg-white ${className}`}>
      {titre && (
        <header className="flex items-center justify-between gap-3 border-b border-trait px-4 py-2.5">
          <h2 className="etiquette">{titre}</h2>
          {droite}
        </header>
      )}
      <div className="p-4">{children}</div>
    </section>
  )
}

export function Kpi({ libelle, valeur, unite, note }) {
  return (
    <div className="border-l border-trait px-4 py-1 first:border-l-0 [&:nth-child(3)]:max-md:border-l-0">
      <div className="etiquette">{libelle}</div>
      <div className="mt-1 flex items-baseline gap-1">
        <span className="num text-2xl text-encre">{valeur}</span>
        {unite && <span className="num text-sm text-gris">{unite}</span>}
      </div>
      {note && <div className="mt-0.5 text-xs text-gris">{note}</div>}
    </div>
  )
}

/** Jauge horizontale d'humidité du sol avec seuil critique, seuil d'irrigation et seuil haut. */
export function JaugeHumidite({ valeur, critique, seuil, haut, min = 18, max = 38 }) {
  const pos = (v) => `${Math.min(100, Math.max(0, ((v - min) / (max - min)) * 100))}%`
  const couleur = valeur == null ? 'bg-gris' : valeur < critique ? 'bg-rouge' : valeur < seuil ? 'bg-ambre' : 'bg-eau'
  return (
    <div>
      <div className="relative h-2.5 bg-papier border border-trait">
        <div className="absolute inset-y-0 left-0 bg-rouge/10" style={{ width: pos(critique) }} />
        <div className={`absolute inset-y-0 left-0 ${couleur} transition-all duration-700`} style={{ width: valeur == null ? 0 : pos(valeur) }} />
        {[critique, seuil, haut].map((s, i) => (
          <div key={i} className="absolute -top-1 -bottom-1 w-px bg-encre/60" style={{ left: pos(s) }} />
        ))}
      </div>
      <div className="relative mt-1 h-4 num text-[10px] text-gris">
        <span className="absolute -translate-x-1/2" style={{ left: pos(critique) }}>{nb(critique)}</span>
        <span className="absolute -translate-x-1/2" style={{ left: pos(seuil) }}>{nb(seuil)}</span>
        <span className="absolute -translate-x-1/2" style={{ left: pos(haut) }}>{nb(haut)}</span>
      </div>
    </div>
  )
}

export function BadgeAction({ action }) {
  const a = ACTIONS[action] || ACTIONS.indeterminee
  return (
    <span className={`inline-flex items-center gap-1.5 text-sm font-medium ${a.couleur}`}>
      <span className={`h-2 w-2 ${a.fond}`} />
      {a.libelle}
    </span>
  )
}

export function Statut({ statut }) {
  const s = STATUTS[statut] || STATUTS.inconnu
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap text-xs ${s.couleur}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${s.point}`} />
      {s.libelle}
    </span>
  )
}

export function Gravite({ gravite }) {
  return <span className={`num border px-1.5 py-px text-[10px] uppercase ${GRAVITES[gravite] || ''}`}>{gravite}</span>
}

export function Risque({ risque }) {
  if (!risque) return <span className="text-xs text-gris">—</span>
  const c = risque.niveau === 'élevé' ? 'text-rouge' : risque.niveau === 'modéré' ? 'text-ambre' : 'text-vert'
  return (
    <span className={`num text-sm ${c}`}>
      {Math.round(risque.probabilite * 100)} % <span className="font-sans text-xs">({risque.niveau})</span>
    </span>
  )
}

export function Chargement({ erreur }) {
  return (
    <div className="py-16 text-center text-sm text-gris">
      {erreur ? `Impossible de joindre l’API : ${erreur}` : 'Chargement…'}
    </div>
  )
}

export function Onglets({ options, valeur, onChange }) {
  return (
    <div className="inline-flex border border-trait bg-white">
      {options.map(([v, l]) => (
        <button key={v} onClick={() => onChange(v)}
          className={`num px-3 py-1 text-xs border-l border-trait first:border-l-0 ${valeur === v ? 'bg-encre text-white' : 'text-gris hover:text-encre'}`}>
          {l}
        </button>
      ))}
    </div>
  )
}
