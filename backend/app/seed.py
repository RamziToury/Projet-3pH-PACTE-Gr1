"""Initialise la base : exploitation Bushland, champs, capteurs et historique des rendements."""
import json

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import DATA_DIR, UNITES
from .models import Capteur, Exploitation, Parcelle, Rendement


def seed(db: Session) -> None:
    if db.scalar(select(Exploitation.id).limit(1)):
        return
    fichier = DATA_DIR / "parcelles.json"
    if not fichier.exists():
        raise RuntimeError(f"{fichier} introuvable : lancez d'abord  python data/generate_bushland.py")
    conf = json.loads(fichier.read_text(encoding="utf-8"))
    e = conf["exploitation"]
    expl = Exploitation(nom=e["nom"], localisation=e["localisation"], latitude=e["latitude"],
                        longitude=e["longitude"], climat=e["climat"])
    db.add(expl)
    db.flush()
    par_code = {}
    for p in conf["parcelles"]:
        parcelle = Parcelle(exploitation_id=expl.id, code=p["code"], nom=p["nom"], surface_ha=p["surface_ha"],
                            culture=p["culture"], type_sol=p["type_sol"], strategie=p["strategie"],
                            methode_irrigation=p["methode_irrigation"], seuil_humidite=p["seuil_humidite"],
                            seuil_haut=p["seuil_haut"])
        db.add(parcelle)
        db.flush()
        par_code[p["code"]] = parcelle.id
        for type_capteur, unite in UNITES.items():
            db.add(Capteur(parcelle_id=parcelle.id, type=type_capteur, unite=unite,
                           profondeur_cm=30 if type_capteur == "humidite_sol" else None))
    hist = DATA_DIR / "historique_saisons.csv"
    if hist.exists():
        for r in pd.read_csv(hist).itertuples():
            db.add(Rendement(parcelle_id=par_code[r.champ], saison=int(r.saison), culture=r.culture,
                             rendement_t_ha=float(r.rendement_t_ha), irrigation_mm=float(r.irrigation_mm),
                             pluie_mm=float(r.pluie_mm), jours_stress=int(r.jours_stress)))
    db.commit()
