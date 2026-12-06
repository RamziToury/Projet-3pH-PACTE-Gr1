"""
Génère le jeu de données du prototype, calibré sur la station USDA-ARS de Bushland (Texas).

Pourquoi un générateur ?
    Les fichiers officiels (Ag Data Commons) sont découpés par année et par culture,
    avec des protocoles différents. En attendant leur import complet (voir import_bushland.py),
    ce script produit des données au même format, réalistes et reproductibles :

    - climat semi-aride de Bushland (35.19 N, 102.10 W, 1170 m) ;
    - sol Pullman argilo-limoneux (capacité au champ ~36 %vol, point de flétrissement ~20 %vol) ;
    - 4 champs de 4,4 ha (NE, SE, NW, SW), comme les 4 lysimètres de pesage ;
    - bilan hydrique FAO-56 (ET0 Hargreaves, Kc par stade, coefficient de stress Ks) ;
    - rendement FAO-33 : Y = Ymax * (1 - Ky * (1 - ETa/ETc)).

Sorties (data/processed/) :
    parcelles.json          description de l'exploitation et des champs
    capteurs_replay.csv     mesures horaires d'une saison, rejouées par le simulateur
    irrigations_replay.csv  irrigations de la saison rejouée
    meteo_replay.csv        météo journalière de la saison rejouée (sert de « prévision » pendant le rejeu)
    historique_saisons.csv  1 ligne par saison et par champ (1990-2025) -> modèle de rendement
    historique_journalier.csv  1 ligne par jour, champ et saison  -> modèle de stress hydrique

Usage : python data/generate_bushland.py [--seed 42] [--saison 2025]
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path(__file__).resolve().parent / "processed"

LAT, LON, ALT = 35.19, -102.10, 1170

# Sol Pullman (fraction volumique en %)
CC = 36.0      # capacité au champ
PF = 20.0      # point de flétrissement
RACINES_MM = 600.0  # profondeur racinaire représentée par la sonde
RU_MM = (CC - PF) / 100 * RACINES_MM   # réserve utile (mm)

CULTURES = {
    # Kc ini / mid / fin, longueurs de stades (j), Ymax t/ha, Ky, p (fraction RU facilement utilisable)
    "Maïs":   dict(kc=(0.30, 1.20, 0.60), stades=(25, 40, 45, 30), ymax=14.5, ky=1.25, p=0.55),
    "Coton":  dict(kc=(0.35, 1.15, 0.70), stades=(30, 50, 55, 25), ymax=5.2, ky=0.85, p=0.65),
    "Sorgho": dict(kc=(0.30, 1.00, 0.55), stades=(20, 35, 40, 30), ymax=9.0, ky=0.90, p=0.55),
    "Soja":   dict(kc=(0.40, 1.15, 0.50), stades=(20, 30, 60, 25), ymax=4.6, ky=0.85, p=0.50),
}

CHAMPS = [
    # code, stratégie d'irrigation (fraction des besoins couverts)
    ("NE", 1.00),
    ("SE", 0.75),
    ("NW", 1.00),
    ("SW", 0.50),
]


def kc_journalier(culture: str, jour: int) -> float:
    c = CULTURES[culture]
    ini, mid, fin = c["kc"]
    l1, l2, l3, l4 = c["stades"]
    if jour < l1:
        return ini
    if jour < l1 + l2:
        return ini + (mid - ini) * (jour - l1) / l2
    if jour < l1 + l2 + l3:
        return mid
    return mid + (fin - mid) * min(1.0, (jour - l1 - l2 - l3) / l4)


def duree(culture: str) -> int:
    return sum(CULTURES[culture]["stades"])


def meteo_saison(rng: np.random.Generator, annee: int, debut: datetime, n: int) -> pd.DataFrame:
    """Météo journalière plausible pour Bushland (mai -> octobre)."""
    doy = np.array([(debut + timedelta(days=i)).timetuple().tm_yday for i in range(n)])
    # Normales : pic de chaleur fin juillet
    tmax_norm = 24 + 9.5 * np.sin((doy - 105) / 365 * 2 * np.pi)
    anomalie_annee = rng.normal(0, 1.0)
    bruit = np.convolve(rng.normal(0, 2.4, n + 6), np.ones(7) / 7 * 2.2, mode="valid")[:n]
    tmax = tmax_norm + anomalie_annee + bruit
    # 0 à 2 vagues de chaleur par saison (>= 35 °C)
    for _ in range(rng.integers(0, 3)):
        d0 = rng.integers(30, max(31, n - 10))
        l = rng.integers(3, 7)
        tmax[d0:d0 + l] += rng.uniform(4, 7)
    tmin = tmax - rng.uniform(13, 16, n)
    # Pluie : ~45 % des années plus sèches que la normale
    p_pluie = 0.16 * (1 + 0.5 * np.sin((doy - 120) / 365 * 2 * np.pi)) * rng.uniform(0.6, 1.3)
    pluie = np.where(rng.random(n) < p_pluie, rng.gamma(0.9, 9.0, n), 0.0)
    pluie = np.round(pluie, 1)
    hr = np.clip(68 - 1.2 * (tmax - 28) + np.where(pluie > 0, 15, 0) + rng.normal(0, 6, n), 18, 98)
    # ET0 Hargreaves (Ra approximé pour 35° N)
    ra = 15.0 + 2.2 * np.sin((doy - 80) / 365 * 2 * np.pi)  # mm/j équivalent
    tmoy = (tmax + tmin) / 2
    et0 = 0.0023 * ra * (tmoy + 17.8) * np.sqrt(np.maximum(tmax - tmin, 0.1)) * 1.15  # vent du Panhandle
    return pd.DataFrame({
        "date": [debut + timedelta(days=i) for i in range(n)],
        "tmax": tmax.round(1), "tmin": tmin.round(1), "hr": hr.round(0),
        "pluie_mm": pluie, "et0_mm": et0.round(2),
    })


def simule_saison(rng, annee, champ, strategie, culture, meteo: pd.DataFrame):
    """Bilan hydrique journalier. Renvoie le détail journalier + résumé de saison."""
    c = CULTURES[culture]
    p = c["p"]
    seuil_raw = RU_MM * (1 - p)          # stock (mm) en dessous duquel la plante stresse
    # Règle FAO : irrigation pleine à 50 % de RU consommée ; les stratégies déficitaires attendent plus longtemps
    seuil_irrig = RU_MM * (0.5 - (1 - strategie) * 0.5)
    stock = RU_MM * rng.uniform(0.70, 0.95)
    lignes, irrigs = [], []
    etc_tot = eta_tot = irr_tot = 0.0
    jours_stress = 0
    for j, m in enumerate(meteo.itertuples()):
        kc = kc_journalier(culture, j)
        etc = kc * m.et0_mm
        ks = 1.0 if stock >= seuil_raw else max(0.0, stock / seuil_raw)
        eta = ks * etc
        irr = 0.0
        # Irrigation (pivot central / goutte-à-goutte enterré à Bushland) avec un délai de 0-2 jours
        if stock < seuil_irrig and j < duree(culture) - 10 and rng.random() < 0.6:
            irr = round(min(32.0, (RU_MM * 0.9 - stock)) * strategie, 1)
            if irr >= 5:
                irrigs.append({"date": m.date, "champ": champ, "dose_mm": irr,
                               "methode": "Pivot central" if champ in ("NE", "SE") else "Goutte-à-goutte enterré"})
            else:
                irr = 0.0
        pluie_eff = m.pluie_mm * 0.85
        stock = stock + pluie_eff + irr * 0.92 - eta
        drainage = max(0.0, stock - RU_MM)
        stock = float(np.clip(stock, 0.0, RU_MM))
        theta = PF + stock / RACINES_MM * 100
        stress = ks < 0.85
        jours_stress += int(stress)
        etc_tot += etc; eta_tot += eta; irr_tot += irr
        lignes.append({
            "saison": annee, "champ": champ, "culture": culture, "jour": j, "date": m.date,
            "humidite_sol": round(theta, 2), "tmax": m.tmax, "tmin": m.tmin, "hr": m.hr,
            "pluie_mm": m.pluie_mm, "et0_mm": m.et0_mm, "kc": round(kc, 3),
            "irrigation_mm": irr, "ks": round(ks, 3), "drainage_mm": round(drainage, 1),
            "stress": int(stress),
        })
    ratio = eta_tot / etc_tot
    jours_chaleur = int((meteo["tmax"] >= 35).sum())
    rendement = c["ymax"] * (1 - c["ky"] * (1 - ratio)) * (1 - 0.006 * jours_chaleur)
    rendement *= rng.normal(1.0, 0.05)
    resume = {
        "saison": annee, "champ": champ, "culture": culture, "strategie": strategie,
        "pluie_mm": round(meteo["pluie_mm"].sum(), 1), "irrigation_mm": round(irr_tot, 1),
        "et0_mm": round(meteo["et0_mm"].sum(), 1), "etc_mm": round(etc_tot, 1), "eta_mm": round(eta_tot, 1),
        "jours_stress": jours_stress, "jours_chaleur": jours_chaleur,
        "tmax_moy": round(meteo["tmax"].mean(), 2), "nb_irrigations": len(irrigs),
        "rendement_t_ha": round(max(0.3, rendement), 2),
    }
    return lignes, irrigs, resume


def culture_du_champ(annee: int, champ: str) -> str:
    """Rotation simple : les paires NE/SE et NW/SW partagent la même culture, comme à Bushland."""
    rotation = ["Maïs", "Coton", "Sorgho", "Soja"]
    decal = 0 if champ in ("NE", "SE") else 1
    return rotation[(annee + decal) % 4]


def horaire(rng, jours: list[dict], irrigs: list[dict], champ: str) -> list[dict]:
    """Passe du journalier à l'horaire pour le rejeu des capteurs."""
    sorties = []
    irr_par_date = {(i["date"].date()): i["dose_mm"] for i in irrigs if i["champ"] == champ}
    prev_theta = jours[0]["humidite_sol"]
    for d in jours:
        base = d["date"]
        theta_fin = d["humidite_sol"]
        pluie_h = np.zeros(24)
        if d["pluie_mm"] > 0:
            h0 = int(rng.integers(14, 22))            # orages d'après-midi
            nb = int(rng.integers(1, 4))
            parts = rng.dirichlet(np.ones(nb)) * d["pluie_mm"]
            for k in range(nb):
                pluie_h[min(23, h0 + k)] += parts[k]
        irr_h = 6 if base.date() in irr_par_date else None
        for h in range(24):
            t = base + timedelta(hours=h)
            # Humidité du sol : séchage progressif, saut à l'heure de l'irrigation/pluie
            frac = (h + 1) / 24
            theta = prev_theta + (theta_fin - prev_theta) * frac
            if irr_h is not None and h >= irr_h:
                theta = max(theta, theta_fin)
            theta += rng.normal(0, 0.12)
            # Température : minimum vers 6 h, maximum vers 15 h
            amp = d["tmax"] - d["tmin"]
            if h < 6:
                f = 0.15 * (6 - h) / 6
            elif h <= 15:
                f = 0.5 - 0.5 * np.cos((h - 6) / 9 * np.pi)
            else:
                f = 0.15 + 0.85 * (0.5 + 0.5 * np.cos((h - 15) / 9 * np.pi))
            temp = d["tmin"] + amp * f
            temp += rng.normal(0, 0.3)
            hr = np.clip(d["hr"] + 18 * np.cos((h - 5) / 24 * 2 * np.pi) + rng.normal(0, 2), 10, 100)
            sorties += [
                {"horodatage": t, "champ": champ, "type": "humidite_sol", "valeur": round(theta, 2)},
                {"horodatage": t, "champ": champ, "type": "temperature_air", "valeur": round(temp, 1)},
                {"horodatage": t, "champ": champ, "type": "humidite_air", "valeur": round(float(hr), 0)},
                {"horodatage": t, "champ": champ, "type": "pluie", "valeur": round(pluie_h[h], 1)},
            ]
        prev_theta = theta_fin
    return sorties


def injecte_anomalies(rng, df: pd.DataFrame) -> pd.DataFrame:
    """Cas limites réalistes pour tester les alertes « capteur suspect »."""
    df = df.copy()
    # 1) Panne de la sonde d'humidité du champ SW pendant 30 h vers le jour 40
    t0 = df["horodatage"].min() + timedelta(days=40, hours=3)
    masque = (df["champ"] == "SW") & (df["type"] == "humidite_sol") & \
             (df["horodatage"] >= t0) & (df["horodatage"] < t0 + timedelta(hours=30))
    df = df[~masque]
    # 2) Quelques valeurs aberrantes (hors plage physique)
    idx = df[(df["type"] == "humidite_sol") & (df["champ"] == "SE")].sample(3, random_state=1).index
    df.loc[idx, "valeur"] = [-9999.0, 87.5, 0.0]
    idx = df[(df["type"] == "temperature_air") & (df["champ"] == "NW")].sample(2, random_state=2).index
    df.loc[idx, "valeur"] = [71.3, -40.0]
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--saison", type=int, default=2025, help="saison rejouée par le simulateur")
    args = ap.parse_args()
    rng = np.random.default_rng(args.seed)
    OUT.mkdir(parents=True, exist_ok=True)

    resumes, journalier = [], []
    replay_capteurs, replay_irrig, replay_meteo = [], [], None
    for annee in range(1990, args.saison + 1):
        debut = datetime(annee, 5, 15)
        meteo = meteo_saison(rng, annee, debut, 150)
        for champ, strat in CHAMPS:
            culture = culture_du_champ(annee, champ)
            n = duree(culture)
            # Variabilité de stratégie d'une année sur l'autre (protocoles de recherche)
            strat_annee = float(np.clip(strat + rng.normal(0, 0.08), 0.3, 1.05)) if annee != args.saison else strat
            lignes, irrigs, resume = simule_saison(rng, annee, champ, strat_annee, culture, meteo.iloc[:n])
            resumes.append(resume)
            journalier += lignes
            if annee == args.saison:
                replay_capteurs += horaire(rng, lignes, irrigs, champ)
                replay_irrig += irrigs
        if annee == args.saison:
            replay_meteo = meteo

    df_res = pd.DataFrame(resumes)
    df_jour = pd.DataFrame(journalier)
    df_cap = pd.DataFrame(replay_capteurs).sort_values(["horodatage", "champ", "type"])
    # Saison rejouée = période commune à tous les champs (avant la première récolte)
    fin = df_cap.groupby("champ")["horodatage"].max().min()
    df_cap = df_cap[df_cap["horodatage"] <= fin]
    replay_irrig = [i for i in replay_irrig if i["date"] <= fin]
    df_cap = injecte_anomalies(rng, df_cap)
    # Ne pas exposer la saison rejouée dans l'historique (elle est « en cours » dans la démo)
    df_res[df_res["saison"] < args.saison].to_csv(OUT / "historique_saisons.csv", index=False)
    df_jour[df_jour["saison"] < args.saison].to_csv(OUT / "historique_journalier.csv", index=False)
    df_cap.to_csv(OUT / "capteurs_replay.csv", index=False)
    pd.DataFrame(replay_irrig).to_csv(OUT / "irrigations_replay.csv", index=False)
    replay_meteo.to_csv(OUT / "meteo_replay.csv", index=False)

    parcelles = {
        "exploitation": {
            "nom": "USDA-ARS Bushland — CPRL",
            "localisation": "Bushland, Texas (États-Unis)",
            "latitude": LAT, "longitude": LON, "altitude_m": ALT,
            "climat": "Semi-aride (transposable au contexte marocain)",
        },
        "saison_rejouee": args.saison,
        "parcelles": [
            {
                "code": champ,
                "nom": f"Champ {champ}",
                "surface_ha": 4.4,
                "culture": culture_du_champ(args.saison, champ),
                "type_sol": "Pullman argilo-limoneux",
                "strategie": "Irrigation pleine" if strat >= 1 else f"Déficitaire {int(strat * 100)} %",
                "methode_irrigation": "Pivot central" if champ in ("NE", "SE") else "Goutte-à-goutte enterré",
                "seuil_humidite": round(PF + RU_MM * 0.5 / RACINES_MM * 100, 1),
                "seuil_haut": round(PF + RU_MM * 0.9 / RACINES_MM * 100, 1),
            }
            for champ, strat in CHAMPS
        ],
        "sol": {"capacite_champ": CC, "point_fletrissement": PF, "profondeur_racinaire_mm": RACINES_MM},
    }
    (OUT / "parcelles.json").write_text(json.dumps(parcelles, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Saisons historiques : {df_res['saison'].nunique() - 1} x {len(CHAMPS)} champs")
    print(f"Mesures rejouées    : {len(df_cap):,} ({df_cap['horodatage'].min()} -> {df_cap['horodatage'].max()})")
    print(f"Irrigations rejouées: {len(replay_irrig)}")
    print(df_res[df_res.saison == args.saison][["champ", "culture", "irrigation_mm", "jours_stress", "rendement_t_ha"]])


if __name__ == "__main__":
    main()
