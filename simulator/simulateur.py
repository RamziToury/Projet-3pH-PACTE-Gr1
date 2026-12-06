"""
Simulateur de capteurs : rejoue les mesures Bushland heure par heure et les envoie à l'API,
comme le feraient de vrais capteurs sur le terrain.

Exemples :
    python simulator/simulateur.py                       # 20 jours pré-chargés, puis 1 h simulée / seconde
    python simulator/simulateur.py --prechargement 60 --vitesse 0.2
    python simulator/simulateur.py --api http://localhost:8000 --pas-reinitialiser
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import pandas as pd
import requests

RACINE = Path(__file__).resolve().parents[1]
DATA = Path(os.getenv("DATA_DIR", RACINE / "data" / "processed"))


def attendre_api(api: str, essais: int = 60):
    for _ in range(essais):
        try:
            if requests.get(f"{api}/api/sante", timeout=2).ok:
                return
        except requests.RequestException:
            pass
        time.sleep(1)
    sys.exit(f"API injoignable sur {api}")


def envoyer(session: requests.Session, api: str, lot: pd.DataFrame, irrigations: pd.DataFrame):
    for i in irrigations.itertuples():
        session.post(f"{api}/api/irrigations", json={"parcelle": i.champ, "date": i.date.isoformat(),
                                                     "dose_mm": i.dose_mm, "methode": i.methode}, timeout=10)
    corps = {"mesures": [{"parcelle": r.champ, "type": r.type, "horodatage": r.horodatage.isoformat(),
                          "valeur": r.valeur} for r in lot.itertuples()]}
    for essai in range(30):  # l'API peut redémarrer pendant le rejeu (--reload) : on patiente
        try:
            r = session.post(f"{api}/api/mesures", json=corps, timeout=60)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            print(f"\n  API indisponible ({type(e).__name__}), nouvel essai dans 2 s…")
            time.sleep(2)
    sys.exit("API toujours indisponible, arrêt du simulateur.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default=os.getenv("API_URL", "http://localhost:8000"))
    ap.add_argument("--prechargement", type=int, default=int(os.getenv("PRECHARGEMENT_JOURS", 20)),
                    help="jours envoyés d'un coup au démarrage (pour avoir des courbes tout de suite)")
    ap.add_argument("--vitesse", type=float, default=float(os.getenv("VITESSE", 1.0)),
                    help="secondes réelles par heure simulée")
    ap.add_argument("--pas-reinitialiser", action="store_true", help="ne pas vider les mesures au démarrage")
    args = ap.parse_args()

    cap = pd.read_csv(DATA / "capteurs_replay.csv", parse_dates=["horodatage"])
    irr = pd.read_csv(DATA / "irrigations_replay.csv", parse_dates=["date"])
    irr["date"] = irr["date"] + pd.Timedelta(hours=6)   # irrigation déclenchée à 6 h
    heures = sorted(cap["horodatage"].unique())
    par_heure = dict(tuple(cap.groupby("horodatage")))

    attendre_api(args.api)
    s = requests.Session()
    if not args.pas_reinitialiser:
        s.post(f"{args.api}/api/simulation/reinitialiser", timeout=10)
        print("Base réinitialisée.")

    debut = heures[0]
    print(f"Saison rejouée : {debut:%d/%m/%Y} -> {heures[-1]:%d/%m/%Y} ({len(heures)} heures, {len(cap):,} mesures)")

    # Pré-chargement par blocs de 24 h
    limite = debut + pd.Timedelta(days=args.prechargement)
    i = 0
    while i < len(heures) and heures[i] < limite:
        bloc = heures[i:i + 24]
        lot = pd.concat([par_heure[h] for h in bloc])
        irr_bloc = irr[(irr["date"] >= bloc[0]) & (irr["date"] <= bloc[-1])]
        envoyer(s, args.api, lot, irr_bloc)
        i += len(bloc)
        print(f"\r  pré-chargement {pd.Timestamp(bloc[-1]):%d/%m %H:%M}", end="", flush=True)
    print()

    # Temps réel accéléré
    print(f"Rejeu en direct : 1 heure simulée toutes les {args.vitesse:g} s (Ctrl+C pour arrêter)")
    try:
        for h in heures[i:]:
            t0 = time.time()
            irr_h = irr[irr["date"] == h]
            rep = envoyer(s, args.api, par_heure[h], irr_h)
            note = f" | {len(irr_h)} irrigation(s)" if len(irr_h) else ""
            if rep.get("suspectes"):
                note += f" | {rep['suspectes']} valeur(s) suspecte(s)"
            print(f"\r  {pd.Timestamp(h):%d/%m/%Y %H:%M}  {rep['enregistrees']} mesures{note}      ", end="", flush=True)
            time.sleep(max(0.0, args.vitesse - (time.time() - t0)))
    except KeyboardInterrupt:
        print("\nArrêt du simulateur.")
    print("\nFin de la saison rejouée.")


if __name__ == "__main__":
    main()
