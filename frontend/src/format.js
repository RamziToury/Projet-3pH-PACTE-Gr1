const MOIS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.']

export const dateCourte = (iso) => {
  if (!iso) return '—'
  const d = new Date(iso)
  return `${String(d.getDate()).padStart(2, '0')} ${MOIS[d.getMonth()]}`
}
export const dateHeure = (iso) => {
  if (!iso) return '—'
  const d = new Date(iso)
  return `${dateCourte(iso)} ${String(d.getHours()).padStart(2, '0')}:00`
}
export const nb = (v, dec = 1) => (v === null || v === undefined || Number.isNaN(v) ? '—' : Number(v).toLocaleString('fr-FR', { minimumFractionDigits: dec, maximumFractionDigits: dec }))

export const ACTIONS = {
  irriguer: { libelle: 'Irriguer', couleur: 'text-eau', fond: 'bg-eau' },
  reporter: { libelle: 'Attendre la pluie', couleur: 'text-ambre', fond: 'bg-ambre' },
  aucune: { libelle: 'Aucune action', couleur: 'text-vert', fond: 'bg-vert' },
  indeterminee: { libelle: 'Indéterminée', couleur: 'text-gris', fond: 'bg-gris' },
}

export const STATUTS = {
  ok: { libelle: 'Correct', couleur: 'text-vert', point: 'bg-vert' },
  sec: { libelle: 'Sous le seuil', couleur: 'text-ambre', point: 'bg-ambre' },
  critique: { libelle: 'Sol trop sec', couleur: 'text-rouge', point: 'bg-rouge' },
  inconnu: { libelle: 'Pas de mesure', couleur: 'text-gris', point: 'bg-gris' },
}

export const TYPES_ALERTE = {
  sol_sec: 'Sol trop sec',
  forte_chaleur: 'Forte chaleur',
  capteur_suspect: 'Capteur suspect',
  capteur_hors_service: 'Capteur hors service',
}

export const GRAVITES = {
  haute: 'text-rouge border-rouge',
  moyenne: 'text-ambre border-ambre',
  technique: 'text-gris border-gris',
}

export const CAPTEURS = {
  humidite_sol: 'Humidité du sol (30 cm)',
  temperature_air: 'Température de l’air',
  humidite_air: 'Humidité de l’air',
  pluie: 'Pluviomètre',
}

export const COULEURS_CHAMPS = { NE: '#2e6b45', SE: '#7fae5a', NW: '#2563a8', SW: '#86a9d6' }

/** Regroupe une série horaire par jour (somme pour pluie et irrigation). */
export function parJour(series) {
  const m = new Map()
  for (const d of series || []) {
    const cle = d.horodatage.slice(0, 10)
    const j = m.get(cle) || { horodatage: `${cle}T00:00:00`, pluie: 0, irrigation: 0 }
    j.pluie = Math.round((j.pluie + (d.pluie || 0)) * 10) / 10
    j.irrigation += d.irrigation || 0
    m.set(cle, j)
  }
  return [...m.values()]
}
