"""
Import des vrais fichiers Bushland (Ag Data Commons) vers le format du prototype.

1. Télécharger les fichiers .xlsx des lysimètres (ex. « Weighing Lysimeter Data for the
   Bushland, Texas Cotton Datasets ») et les placer dans data/raw/.
2. Ouvrir un fichier, repérer les noms exacts des colonnes et compléter COLONNES ci-dessous
   (les fichiers changent légèrement de format selon l'année et la culture).
3. Lancer :  python data/import_bushland.py --saison 2018 --culture Coton
   -> écrit data/processed/capteurs_replay.csv au même format que le générateur.

Le simulateur et l'API n'ont rien à changer : ils lisent le même CSV.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parent / "raw"
OUT = Path(__file__).resolve().parent / "processed"

# À adapter après ouverture d'un fichier : nom de colonne Bushland -> type de capteur du prototype
COLONNES = {
    "date": ["Date", "DATE", "Timestamp"],
    "humidite_sol": ["SWC_30cm", "Soil water content 30 cm", "VWC_30"],
    "temperature_air": ["Ta", "Air temperature", "TA_2m"],
    "humidite_air": ["RH", "Relative humidity", "RH_2m"],
    "pluie": ["Rain", "Precipitation", "P_mm"],
}
# Les fichiers lysimètres ont souvent une feuille ou un suffixe par champ
CHAMPS = ["NE", "SE", "NW", "SW"]


def trouve(df: pd.DataFrame, candidats: list[str]) -> str | None:
    for c in candidats:
        for col in df.columns:
            if str(col).strip().lower() == c.lower():
                return col
    return None


def lit_fichier(chemin: Path, champ: str) -> pd.DataFrame:
    feuilles = pd.read_excel(chemin, sheet_name=None)
    feuille = next((f for n, f in feuilles.items() if champ in str(n).upper()), next(iter(feuilles.values())))
    col_date = trouve(feuille, COLONNES["date"])
    if col_date is None:
        raise ValueError(f"{chemin.name} : colonne de date introuvable, complétez COLONNES['date']")
    lignes = []
    for type_capteur, candidats in COLONNES.items():
        if type_capteur == "date":
            continue
        col = trouve(feuille, candidats)
        if col is None:
            print(f"  ! {chemin.name} [{champ}] : pas de colonne pour {type_capteur}")
            continue
        part = feuille[[col_date, col]].rename(columns={col_date: "horodatage", col: "valeur"})
        part["type"] = type_capteur
        part["champ"] = champ
        lignes.append(part)
    df = pd.concat(lignes)
    df["horodatage"] = pd.to_datetime(df["horodatage"], errors="coerce")
    df["valeur"] = pd.to_numeric(df["valeur"], errors="coerce")
    return df.dropna()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--saison", type=int, required=True)
    ap.add_argument("--culture", required=True)
    args = ap.parse_args()
    fichiers = sorted(RAW.glob("*.xlsx"))
    if not fichiers:
        raise SystemExit("Aucun fichier dans data/raw/. Téléchargez d'abord les jeux Bushland.")
    morceaux = []
    for f in fichiers:
        for champ in CHAMPS:
            try:
                morceaux.append(lit_fichier(f, champ))
            except ValueError as e:
                print("  !", e)
    df = pd.concat(morceaux)
    df = df[df["horodatage"].dt.year == args.saison]
    # Normalisation : mesures horaires (moyenne, somme pour la pluie)
    df["horodatage"] = df["horodatage"].dt.floor("h")
    agg = df.groupby(["horodatage", "champ", "type"])["valeur"]
    sortie = pd.concat([
        agg.mean()[lambda s: s.index.get_level_values("type") != "pluie"],
        agg.sum()[lambda s: s.index.get_level_values("type") == "pluie"],
    ]).reset_index().sort_values(["horodatage", "champ", "type"])
    # Teneur en eau en m3/m3 -> %vol
    sol = sortie["type"] == "humidite_sol"
    if sortie.loc[sol, "valeur"].median() < 1:
        sortie.loc[sol, "valeur"] *= 100
    OUT.mkdir(exist_ok=True)
    sortie.to_csv(OUT / "capteurs_replay.csv", index=False)
    print(f"{len(sortie):,} mesures écrites dans data/processed/capteurs_replay.csv")


if __name__ == "__main__":
    main()
