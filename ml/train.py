"""
Premiers modèles d'IA (mi-parcours S1) — entraînés et évalués sur un jeu de test distinct.

1. Prédiction du rendement par parcelle et par saison (régression)   -> MAE, RMSE, R²
2. Détection du stress hydrique à 48 h (classification)                -> précision, rappel, F1

Découpage temporel : saisons 1990-2015 pour l'entraînement, 2016-2024 pour le test.
(Un découpage aléatoire mélangerait des jours d'une même saison entre train et test et gonflerait les scores.)

Usage : python ml/train.py
Sorties : ml/artefacts/{rendement.joblib, stress.joblib, rapport.json, *.png}
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import (confusion_matrix, f1_score, mean_absolute_error, mean_squared_error,
                             precision_score, r2_score, recall_score)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from features import FEATURES_RENDEMENT, FEATURES_STRESS, features_stress_journalier, one_hot_culture  # noqa: E402

RACINE = Path(__file__).resolve().parents[1]
DATA = RACINE / "data" / "processed"
OUT = RACINE / "ml" / "artefacts"
ANNEE_COUPURE = 2015
SEUIL_PROBA = 0.5


def metr_reg(y, p):
    return {"mae": round(mean_absolute_error(y, p), 3), "rmse": round(float(np.sqrt(mean_squared_error(y, p))), 3),
            "r2": round(r2_score(y, p), 3)}


def metr_clf(y, p):
    return {"precision": round(precision_score(y, p, zero_division=0), 3),
            "rappel": round(recall_score(y, p, zero_division=0), 3),
            "f1": round(f1_score(y, p, zero_division=0), 3),
            "matrice": confusion_matrix(y, p).tolist()}


def modele_rendement():
    df = one_hot_culture(pd.read_csv(DATA / "historique_saisons.csv"))
    train, test = df[df.saison <= ANNEE_COUPURE], df[df.saison > ANNEE_COUPURE]
    X_tr, y_tr, X_te, y_te = train[FEATURES_RENDEMENT], train.rendement_t_ha, test[FEATURES_RENDEMENT], test.rendement_t_ha

    # Référence naïve : rendement moyen de la culture sur les saisons d'entraînement
    moy = train.groupby("culture").rendement_t_ha.mean()
    p_naif = test.culture.map(moy)
    lin = LinearRegression().fit(X_tr, y_tr)
    rf = RandomForestRegressor(n_estimators=400, min_samples_leaf=2, random_state=0).fit(X_tr, y_tr)
    p_rf = rf.predict(X_te)

    joblib.dump({"modele": rf, "features": FEATURES_RENDEMENT}, OUT / "rendement.joblib")
    return {
        "cible": "Rendement (t/ha) par champ et par saison",
        "algorithme": "Random Forest (400 arbres)",
        "n_train": len(train), "n_test": len(test),
        "periode_train": f"{train.saison.min()}-{train.saison.max()}",
        "periode_test": f"{test.saison.min()}-{test.saison.max()}",
        "comparaison": {
            "Moyenne par culture (référence)": metr_reg(y_te, p_naif),
            "Régression linéaire": metr_reg(y_te, lin.predict(X_te)),
            "Random Forest": metr_reg(y_te, p_rf),
        },
        "importances": sorted([{"variable": f, "importance": round(float(i), 4)}
                               for f, i in zip(FEATURES_RENDEMENT, rf.feature_importances_)],
                              key=lambda d: -d["importance"]),
        "points_test": [{"saison": int(s), "champ": c, "culture": cu, "reel": float(r), "predit": round(float(p), 2)}
                        for s, c, cu, r, p in zip(test.saison, test.champ, test.culture, y_te, p_rf)],
    }


def modele_stress():
    jours = pd.read_csv(DATA / "historique_journalier.csv")
    df = features_stress_journalier(jours).dropna(subset=["stress_48h", "tmax_prevue_48h"])
    df["stress_48h"] = df["stress_48h"].astype(int)
    an = df["date"].dt.year
    train, test = df[an <= ANNEE_COUPURE], df[an > ANNEE_COUPURE]
    X_tr, y_tr, X_te, y_te = train[FEATURES_STRESS], train.stress_48h, test[FEATURES_STRESS], test.stress_48h

    # Référence : la règle à seuil du S1 (humidité sous le seuil d'irrigation de 28 %vol)
    p_regle = (test.humidite_sol < 28.0).astype(int)
    poids = np.where(y_tr == 1, (y_tr == 0).sum() / max(1, (y_tr == 1).sum()), 1.0)
    gb = GradientBoostingClassifier(n_estimators=300, max_depth=3, learning_rate=0.05, random_state=0)
    gb.fit(X_tr, y_tr, sample_weight=poids)
    proba = gb.predict_proba(X_te)[:, 1]
    p_gb = (proba >= SEUIL_PROBA).astype(int)

    joblib.dump({"modele": gb, "features": FEATURES_STRESS, "seuil": SEUIL_PROBA}, OUT / "stress.joblib")
    return {
        "cible": "Stress hydrique dans les 48 h (Ks < 0,85)",
        "algorithme": "Gradient Boosting (300 arbres, profondeur 3), classes pondérées",
        "n_train": len(train), "n_test": len(test),
        "taux_positifs_test": round(float(y_te.mean()), 3),
        "periode_train": f"{an.min()}-{ANNEE_COUPURE}", "periode_test": f"{ANNEE_COUPURE + 1}-{an.max()}",
        "comparaison": {
            "Règle à seuil du S1 (référence)": metr_clf(y_te, p_regle),
            "Gradient Boosting": metr_clf(y_te, p_gb),
        },
        "importances": sorted([{"variable": f, "importance": round(float(i), 4)}
                               for f, i in zip(FEATURES_STRESS, gb.feature_importances_)],
                              key=lambda d: -d["importance"]),
    }


def figures(rapport):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    r = rapport["rendement"]
    pts = pd.DataFrame(r["points_test"])
    fig, ax = plt.subplots(figsize=(5, 5), dpi=150)
    for cu, g in pts.groupby("culture"):
        ax.scatter(g.reel, g.predit, label=cu, s=28)
    lim = [0, max(pts.reel.max(), pts.predit.max()) * 1.05]
    ax.plot(lim, lim, color="#999", lw=1, ls="--")
    ax.set(xlim=lim, ylim=lim, xlabel="Rendement réel (t/ha)", ylabel="Rendement prédit (t/ha)",
           title=f"Rendement — test {r['periode_test']}")
    ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig(OUT / "rendement_reel_vs_predit.png"); plt.close(fig)

    s = rapport["stress"]
    m = np.array(s["comparaison"]["Gradient Boosting"]["matrice"])
    fig, ax = plt.subplots(figsize=(4, 3.6), dpi=150)
    ax.imshow(m, cmap="Blues")
    for i in range(2):
        for j in range(2):
            ax.text(j, i, m[i, j], ha="center", va="center", color="white" if m[i, j] > m.max() / 2 else "black")
    ax.set(xticks=[0, 1], yticks=[0, 1], xticklabels=["Pas de stress", "Stress"], yticklabels=["Pas de stress", "Stress"],
           xlabel="Prédit", ylabel="Réel", title="Stress hydrique 48 h — matrice de confusion")
    fig.tight_layout(); fig.savefig(OUT / "stress_matrice_confusion.png"); plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rapport = {"genere_le": datetime.now().isoformat(timespec="minutes"),
               "rendement": modele_rendement(), "stress": modele_stress()}
    (OUT / "rapport.json").write_text(json.dumps(rapport, ensure_ascii=False, indent=2), encoding="utf-8")
    figures(rapport)
    print("Rendement :")
    for k, v in rapport["rendement"]["comparaison"].items():
        print(f"  {k:<34} MAE={v['mae']:.2f}  RMSE={v['rmse']:.2f}  R²={v['r2']:.2f}")
    print("Stress hydrique 48 h :")
    for k, v in rapport["stress"]["comparaison"].items():
        print(f"  {k:<34} précision={v['precision']:.2f}  rappel={v['rappel']:.2f}  F1={v['f1']:.2f}")


if __name__ == "__main__":
    main()
