"""Prévisions météo : jeu rejoué (cohérent avec la date simulée) ou Open-Meteo, avec cache."""
from __future__ import annotations

import json
import time
from datetime import datetime, timedelta
from functools import lru_cache

import httpx
import pandas as pd

from ..config import ARTEFACTS_DIR, DATA_DIR, OPEN_METEO_URL

_cache: dict = {"t": 0.0, "data": None}
CACHE_FICHIER = ARTEFACTS_DIR.parent / ".cache_open_meteo.json"


@lru_cache(maxsize=1)
def _meteo_replay() -> pd.DataFrame:
    f = DATA_DIR / "meteo_replay.csv"
    if not f.exists():
        return pd.DataFrame(columns=["date", "tmax", "tmin", "hr", "pluie_mm", "et0_mm"])
    df = pd.read_csv(f, parse_dates=["date"])
    df["date"] = df["date"].dt.date
    return df


def prevision_replay(maintenant: datetime, jours: int = 2) -> dict:
    """Prévision sur les `jours` suivant la date simulée (le jeu rejoué sert de « prévision parfaite »)."""
    df = _meteo_replay()
    d0 = maintenant.date()
    fen = df[(df["date"] > d0) & (df["date"] <= d0 + timedelta(days=jours))]
    f48 = fen[fen["date"] <= d0 + timedelta(days=2)]
    return {
        "source": "replay",
        "pluie_48h_mm": round(float(f48["pluie_mm"].sum()), 1) if len(f48) else None,
        "tmax_48h": round(float(f48["tmax"].max()), 1) if len(f48) else None,
        "jours": [
            {"date": str(r.date), "tmax": r.tmax, "tmin": r.tmin, "pluie_mm": r.pluie_mm, "et0_mm": r.et0_mm}
            for r in fen.itertuples()
        ],
    }


def prevision_open_meteo(lat: float, lon: float) -> dict:
    """Prévisions réelles à 48 h. Cache 1 h en mémoire + fichier en cas de coupure réseau."""
    if _cache["data"] and time.time() - _cache["t"] < 3600:
        return _cache["data"]
    try:
        r = httpx.get(OPEN_METEO_URL, params={
            "latitude": lat, "longitude": lon, "forecast_days": 3, "timezone": "auto",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,et0_fao_evapotranspiration",
            "current": "temperature_2m,relative_humidity_2m,precipitation,wind_speed_10m",
        }, timeout=6)
        r.raise_for_status()
        j = r.json()
        d = j["daily"]
        data = {
            "source": "open-meteo", "en_cache": False,
            "actuel": j.get("current"),
            "pluie_48h_mm": round(sum(d["precipitation_sum"][1:3]), 1),
            "tmax_48h": max(d["temperature_2m_max"][1:3]),
            "jours": [{"date": d["time"][i], "tmax": d["temperature_2m_max"][i], "tmin": d["temperature_2m_min"][i],
                       "pluie_mm": d["precipitation_sum"][i], "et0_mm": d["et0_fao_evapotranspiration"][i]}
                      for i in range(len(d["time"]))],
            "recupere_le": datetime.now().isoformat(timespec="minutes"),
        }
        _cache.update(t=time.time(), data=data)
        try:
            CACHE_FICHIER.parent.mkdir(parents=True, exist_ok=True)
            CACHE_FICHIER.write_text(json.dumps(data))
        except OSError:
            pass
        return data
    except Exception as exc:  # réseau coupé, API indisponible…
        if CACHE_FICHIER.exists():
            data = json.loads(CACHE_FICHIER.read_text())
            data["en_cache"] = True
            return data
        return {"source": "open-meteo", "indisponible": True, "erreur": type(exc).__name__}
