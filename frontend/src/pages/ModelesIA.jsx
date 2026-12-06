import { Bar, BarChart, CartesianGrid, Legend, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from 'recharts'
import { useApi } from '../api'
import { Chargement, Panneau } from '../components/ui'
import { nb } from '../format'

const COUL_CULT = { 'Maïs': '#2e6b45', Coton: '#b7791f', Sorgho: '#2563a8', Soja: '#6b706c' }

function Comparaison({ comparaison, colonnes }) {
  const noms = Object.keys(comparaison)
  return (
    <table className="w-full text-sm">
      <thead><tr className="etiquette text-right"><th className="pb-2 text-left font-normal">Modèle</th>{colonnes.map(([k, l]) => <th key={k} className="pb-2 font-normal">{l}</th>)}</tr></thead>
      <tbody className="num text-right">
        {noms.map((n, i) => (
          <tr key={n} className={`border-t border-trait ${i === noms.length - 1 ? 'font-semibold' : 'text-gris'}`}>
            <td className="py-2 text-left font-sans">{n}</td>
            {colonnes.map(([k]) => <td key={k}>{nb(comparaison[n][k], 2)}</td>)}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function Importances({ data }) {
  return (
    <div className="h-64">
      <ResponsiveContainer>
        <BarChart data={data.slice(0, 8)} layout="vertical" margin={{ top: 0, right: 10, left: 40, bottom: 0 }}>
          <XAxis type="number" hide />
          <YAxis type="category" dataKey="variable" tickLine={false} axisLine={false} width={110} />
          <Tooltip formatter={(v) => nb(v, 3)} />
          <Bar dataKey="importance" fill="#1b1f1d" barSize={10} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

function Matrice({ m }) {
  const lab = ['Pas de stress', 'Stress']
  const max = Math.max(...m.flat())
  return (
    <table className="num text-sm">
      <thead><tr><th /><th className="etiquette px-3 pb-1 font-normal" colSpan={2}>Prédit</th></tr>
        <tr><th /><th className="px-3 pb-1 text-xs font-normal text-gris">{lab[0]}</th><th className="px-3 pb-1 text-xs font-normal text-gris">{lab[1]}</th></tr></thead>
      <tbody>
        {m.map((ligne, i) => (
          <tr key={i}>
            <td className="pr-3 text-right font-sans text-xs text-gris">Réel : {lab[i]}</td>
            {ligne.map((v, j) => (
              <td key={j} className="h-14 w-28 border border-white text-center" style={{ background: `rgba(37,99,168,${0.08 + 0.8 * v / max})`, color: v / max > 0.5 ? 'white' : '#1b1f1d' }}>{v}</td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export default function ModelesIA() {
  const { donnees: r, erreur } = useApi('/ia/rapport', 0)
  if (!r) return <Chargement erreur={erreur} />
  const rd = r.rendement
  const st = r.stress
  const max = Math.ceil(Math.max(...rd.points_test.map((p) => Math.max(p.reel, p.predit))))
  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-lg font-semibold">Premiers modèles d’IA</h1>
        <p className="text-sm text-gris">Entraînés sur {rd.periode_train}, évalués sur un jeu de test distinct ({rd.periode_test}). Découpage par saison pour éviter toute fuite de données.</p>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panneau titre="1 · Prédiction du rendement (régression)" droite={<span className="num text-[11px] text-gris">{rd.n_train} train / {rd.n_test} test</span>}>
          <p className="mb-3 text-sm">{rd.cible} — <span className="text-gris">{rd.algorithme}</span></p>
          <Comparaison comparaison={rd.comparaison} colonnes={[['mae', 'MAE (t/ha)'], ['rmse', 'RMSE (t/ha)'], ['r2', 'R²']]} />
          <div className="mt-4 h-72">
            <ResponsiveContainer>
              <ScatterChart margin={{ top: 5, right: 5, left: -15, bottom: 5 }}>
                <CartesianGrid stroke="#eceeeb" />
                <XAxis type="number" dataKey="reel" name="Réel" domain={[0, max]} tickLine={false} unit=" t" />
                <YAxis type="number" dataKey="predit" name="Prédit" domain={[0, max]} tickLine={false} unit=" t" />
                <ZAxis range={[36, 36]} />
                <ReferenceLine segment={[{ x: 0, y: 0 }, { x: max, y: max }]} stroke="#999" strokeDasharray="4 4" />
                <Tooltip formatter={(v, n) => [nb(v, 2), n]} />
                <Legend wrapperStyle={{ fontSize: 12 }} />
                {Object.keys(COUL_CULT).map((c) => (
                  <Scatter key={c} name={c} data={rd.points_test.filter((p) => p.culture === c)} fill={COUL_CULT[c]} isAnimationActive={false} />
                ))}
              </ScatterChart>
            </ResponsiveContainer>
          </div>
          <p className="text-xs text-gris">Réel vs prédit sur les saisons de test. Plus les points sont proches de la diagonale, meilleure est la prédiction.</p>
        </Panneau>

        <Panneau titre="2 · Détection du stress hydrique à 48 h (classification)" droite={<span className="num text-[11px] text-gris">{nb(st.n_train, 0)} train / {nb(st.n_test, 0)} test</span>}>
          <p className="mb-3 text-sm">{st.cible} — <span className="text-gris">{st.algorithme}</span></p>
          <Comparaison comparaison={st.comparaison} colonnes={[['precision', 'Précision'], ['rappel', 'Rappel'], ['f1', 'F1']]} />
          <div className="mt-5 flex justify-center"><Matrice m={st.comparaison['Gradient Boosting'].matrice} /></div>
          <p className="mt-4 text-xs text-gris">
            Taux de jours stressés dans le test : {nb(st.taux_positifs_test * 100)} %. La règle à seuil du S1 détecte presque tous les stress mais déclenche beaucoup de fausses alertes ;
            le modèle garde le rappel et améliore nettement la précision. Ses prédictions sont déjà affichées sur l’accueil (risque de stress 48 h).
          </p>
        </Panneau>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Panneau titre="Variables les plus utiles — rendement"><Importances data={rd.importances} /></Panneau>
        <Panneau titre="Variables les plus utiles — stress hydrique"><Importances data={st.importances} /></Panneau>
      </div>
      <p className="text-xs text-gris">Rapport généré le {r.genere_le.replace('T', ' à ')} par <span className="num">ml/train.py</span>. Prochaine étape (S2) : intégrer la prédiction de rendement dans le tableau de bord et réentraîner sur les fichiers Bushland complets.</p>
    </div>
  )
}
