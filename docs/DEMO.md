# Démonstration mi-parcours (≈ 6 min)

**Avant la séance** : lancer `docker compose up --build` (ou l'option sans Docker), attendre que la date simulée avance dans l'en-tête. Pour arriver directement sur une période riche (chaleur, panne de capteur au jour 40) :
`python simulator/simulateur.py --prechargement 38 --vitesse 1`

1. **Accueil (1 min)** — Exploitation Bushland, 4 champs, 2 stratégies (pleine vs déficitaire). Montrer les jauges d'humidité (seuil critique, seuil d'irrigation, seuil haut), la recommandation de chaque champ et la date simulée qui avance.
2. **Tableau de bord d'un champ (1 min 30)** — Champ SW (déficitaire 50 %) : courbe d'humidité qui passe sous le seuil, saut après une irrigation, historique des recommandations (« Irriguer » → « Attendre la pluie » quand de la pluie est prévue). Modifier le seuil d'irrigation en direct : la recommandation est recalculée.
3. **Alertes (1 min)** — Forte chaleur (mesurée ou prévue ≥ 35 °C), sol trop sec, et cas limites : valeurs aberrantes ignorées (−9999, 71 °C), sonde SW muette 30 h → « capteur hors service ». Acquitter une alerte.
4. **Statistiques (30 s)** — Eau apportée vs pluie, temps passé sous le seuil : la stratégie déficitaire économise de l'eau mais passe plus de temps en stress.
5. **Modèles IA (1 min 30)** — Découpage temporel train/test. Rendement : MAE 0,53 t/ha contre 1,14 pour la référence. Stress à 48 h : F1 0,94 contre 0,81 pour la règle à seuil (beaucoup moins de fausses alertes). Le risque IA est déjà affiché sur l'accueil.
6. **Code et GitHub (30 s)** — Architecture modulaire (données / règles / interface), tests du moteur de règles (`pytest`), Swagger sur `/docs`.

**Questions probables**
- *Pourquoi des données générées ?* Accès aux fichiers bloqué pendant le développement ; générateur calibré sur Bushland, même format que l'import réel (`data/import_bushland.py`), bascule prévue.
- *Pourquoi un découpage par saison ?* Un découpage aléatoire mettrait des jours voisins d'une même saison dans train et test et gonflerait les scores.
- *Différence règle / IA ?* La règle réagit quand le sol est déjà sous le seuil ; le modèle anticipe le stress à 48 h en combinant humidité, tendance, chaleur et prévisions.
