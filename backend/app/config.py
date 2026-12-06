import os
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{RACINE / 'agriprecision.db'}")
DATA_DIR = Path(os.getenv("DATA_DIR", RACINE / "data" / "processed"))
ARTEFACTS_DIR = Path(os.getenv("ARTEFACTS_DIR", RACINE / "ml" / "artefacts"))

# Prévisions utilisées par le moteur de règles :
#   "replay"     -> météo du jeu rejoué (cohérente avec la date simulée) — défaut pour la démo
#   "open-meteo" -> vraies prévisions Open-Meteo (pour un fonctionnement en temps réel)
METEO_REGLES = os.getenv("METEO_REGLES", "replay")
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"

# Règles (cf. rapport Go/noGo, section « Moteur de recommandations et alertes »)
PLUIE_REPORT_MM = float(os.getenv("PLUIE_REPORT_MM", 5))       # pluie prévue sur 48 h pour reporter
TEMP_CHALEUR_C = float(os.getenv("TEMP_CHALEUR_C", 35))        # seuil d'alerte forte chaleur
MARGE_CRITIQUE = 0.10                                           # seuil critique = seuil - 10 %
SILENCE_CAPTEUR_H = 24                                          # capteur muet -> hors service
DOSE_MAX_MM = 35.0
PROFONDEUR_RACINAIRE_MM = 600.0

# Plages physiques plausibles par type de capteur
PLAGES = {
    "humidite_sol": (5.0, 60.0),
    "temperature_air": (-30.0, 55.0),
    "humidite_air": (0.0, 100.0),
    "pluie": (0.0, 150.0),
}
UNITES = {"humidite_sol": "%vol", "temperature_air": "°C", "humidite_air": "%", "pluie": "mm"}
