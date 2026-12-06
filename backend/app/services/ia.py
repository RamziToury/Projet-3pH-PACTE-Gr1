"""Utilisation des modèles entraînés (ml/train.py) dans la plateforme."""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from functools import lru_cache

import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import ARTEFACTS_DIR, RACINE
from ..models import Capteur, Irrigation, Mesure, Parcelle

sys.path.insert(0, str(RACINE / "ml"))
from features import features_stress_journalier  # noqa: E402


@lru_cache(maxsize=1)
def _modele_stress():
    f = ARTEFACTS_DIR / "stress.joblib"
    if not f.exists():
        return None
    import joblib
    return joblib.load(f)


def rapport() -> dict | None:
    f = ARTEFACTS_DIR / "rapport.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def risque_stress(db: Session, p: Parcelle, maintenant: datetime, prev: dict) -> dict | None:
    """Probabilité de stress hydrique dans les 48 h pour une parcelle, à partir des 4 derniers jours."""
    m = _modele_stress()
    if m is None:
        return None
    debut = maintenant - timedelta(days=4)
    rows = db.execute(
        select(Capteur.type, Mesure.horodatage, Mesure.valeur).join(Capteur, Capteur.id == Mesure.capteur_id)
        .where(Capteur.parcelle_id == p.id, Mesure.valide.is_(True), Mesure.horodatage > debut,
               Mesure.horodatage <= maintenant)).all()
    if not rows:
        return None
    df = pd.DataFrame(rows, columns=["type", "h", "v"])
    df["date"] = pd.to_datetime(df["h"]).dt.normalize()
    piv = df.pivot_table(index="date", columns="type", values="v", aggfunc=["mean", "max", "min", "sum"])
    jours = pd.DataFrame(index=piv.index)
    jours["humidite_sol"] = piv.get(("mean", "humidite_sol"))
    jours["tmax"] = piv.get(("max", "temperature_air"))
    jours["tmin"] = piv.get(("min", "temperature_air"))
    jours["hr"] = piv.get(("mean", "humidite_air"))
    jours["pluie_mm"] = piv.get(("sum", "pluie"))
    irr = db.execute(select(func.date(Irrigation.date), func.sum(Irrigation.dose_mm))
                     .where(Irrigation.parcelle_id == p.id, Irrigation.date > debut)
                     .group_by(func.date(Irrigation.date))).all()
    irr_map = {pd.Timestamp(str(d)): v for d, v in irr}
    jours["irrigation_mm"] = [irr_map.get(d, 0.0) for d in jours.index]
    jours = jours.ffill().dropna(subset=["humidite_sol", "tmax"])
    if jours.empty:
        return None
    premiere = db.scalar(select(func.min(Mesure.horodatage)))
    jours = jours.reset_index()
    jours["champ"] = p.code
    jours["culture"] = p.culture
    jours["jour"] = (jours["date"] - pd.Timestamp(premiere).normalize()).dt.days
    jours["pluie_prevue_48h"] = prev.get("pluie_48h_mm") or 0.0
    jours["tmax_prevue_48h"] = prev.get("tmax_48h") or jours["tmax"].iloc[-1]
    X = features_stress_journalier(jours)[m["features"]].iloc[[-1]]
    proba = float(m["modele"].predict_proba(X)[0, 1])
    niveau = "élevé" if proba >= 0.7 else "modéré" if proba >= m["seuil"] else "faible"
    return {"probabilite": round(proba, 3), "niveau": niveau}
