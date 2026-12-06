import { useCallback, useEffect, useRef, useState } from 'react'

export async function api(chemin, options = {}) {
  const r = await fetch(`/api${chemin}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
    body: options.body ? JSON.stringify(options.body) : undefined,
  })
  if (!r.ok) {
    const detail = await r.json().catch(() => ({}))
    throw new Error(detail.detail || `Erreur ${r.status}`)
  }
  return r.json()
}

/** Charge une ressource et la rafraîchit toutes les `intervalle` ms (0 = pas de rafraîchissement). */
export function useApi(chemin, intervalle = 3000) {
  const [donnees, setDonnees] = useState(null)
  const [erreur, setErreur] = useState(null)
  const actif = useRef(true)
  const charger = useCallback(() => {
    if (!chemin) return
    api(chemin)
      .then((d) => { if (actif.current) { setDonnees(d); setErreur(null) } })
      .catch((e) => actif.current && setErreur(e.message))
  }, [chemin])
  useEffect(() => {
    actif.current = true
    charger()
    const t = intervalle ? setInterval(charger, intervalle) : null
    return () => { actif.current = false; if (t) clearInterval(t) }
  }, [charger, intervalle])
  return { donnees, erreur, recharger: charger }
}
