"""
Variables d'entrée des modèles, partagées entre l'entraînement (ml/train.py)
et la plateforme (backend/app/services/ia.py) pour garantir les mêmes calculs.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

CULTURES = ["Maïs", "Coton", "Sorgho", "Soja"]

FEATURES_STRESS = [
    "humidite_sol", "delta_sol_3j", "tmax", "tmin", "hr", "pluie_3j", "irrigation_3j", "et0_mm",
    "jour", "pluie_prevue_48h", "tmax_prevue_48h",
] + [f"culture_{c}" for c in CULTURES]

FEATURES_RENDEMENT = [
    "irrigation_mm", "pluie_mm", "et0_mm", "jours_stress", "jours_chaleur", "tmax_moy", "nb_irrigations",
] + [f"culture_{c}" for c in CULTURES]


def et0_hargreaves(tmax, tmin, jour_annee):
    """ET0 (mm/j) par Hargreaves, rayonnement extraterrestre approché pour 35° N."""
    ra = 15.0 + 2.2 * np.sin((np.asarray(jour_annee) - 80) / 365 * 2 * np.pi)
    tmoy = (np.asarray(tmax) + np.asarray(tmin)) / 2
    return 0.0023 * ra * (tmoy + 17.8) * np.sqrt(np.maximum(np.asarray(tmax) - np.asarray(tmin), 0.1))


def one_hot_culture(df: pd.DataFrame) -> pd.DataFrame:
    for c in CULTURES:
        df[f"culture_{c}"] = (df["culture"] == c).astype(int)
    return df


def features_stress_journalier(jours: pd.DataFrame) -> pd.DataFrame:
    """
    `jours` : une ligne par jour et par champ avec date, culture, jour, humidite_sol (moyenne),
    tmax, tmin, hr, pluie_mm, irrigation_mm. Ajoute les variables et la cible stress_48h si `stress` existe.
    """
    df = jours.sort_values(["champ", "date"]).copy()
    df["date"] = pd.to_datetime(df["date"])
    g = df.groupby(["champ", df["date"].dt.year])
    df["delta_sol_3j"] = df["humidite_sol"] - g["humidite_sol"].shift(3)
    df["pluie_3j"] = g["pluie_mm"].transform(lambda s: s.rolling(3, min_periods=1).sum())
    df["irrigation_3j"] = g["irrigation_mm"].transform(lambda s: s.rolling(3, min_periods=1).sum())
    df["et0_mm"] = et0_hargreaves(df["tmax"], df["tmin"], df["date"].dt.dayofyear)
    if "pluie_prevue_48h" not in df:
        df["pluie_prevue_48h"] = g["pluie_mm"].shift(-1).fillna(0) + g["pluie_mm"].shift(-2).fillna(0)
        df["tmax_prevue_48h"] = pd.concat([g["tmax"].shift(-1), g["tmax"].shift(-2)], axis=1).max(axis=1)
    if "stress" in df:
        df["stress_48h"] = pd.concat([g["stress"].shift(-1), g["stress"].shift(-2)], axis=1).max(axis=1)
    df["delta_sol_3j"] = df["delta_sol_3j"].fillna(0)
    return one_hot_culture(df)
