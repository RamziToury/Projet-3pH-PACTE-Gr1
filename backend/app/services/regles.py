"""
Moteur de règles du S1 : fonctions pures, sans base de données (faciles à tester).

| Règle               | Condition                                                   | Sortie                    |
|---------------------|-------------------------------------------------------------|---------------------------|
| Irriguer            | humidité < seuil ET pluie prévue 48 h < 5 mm                 | « irriguer » + dose       |
| Reporter            | humidité < seuil MAIS pluie prévue 48 h >= 5 mm              | « reporter »              |
| Ne rien faire       | humidité >= seuil                                           | « aucune »                |
| Alerte sol sec      | humidité < seuil critique (seuil - 10 %)                     | gravité haute             |
| Alerte forte chaleur| température mesurée ou prévue >= 35 °C                       | gravité moyenne           |
| Capteur suspect     | valeur hors plage physique                                   | alerte technique          |
| Capteur hors service| aucune mesure depuis 24 h                                    | alerte technique          |
"""
from __future__ import annotations

from dataclasses import dataclass, field

HYSTERESIS = 0.5   # %vol : évite d'alterner irriguer / aucune à cause du bruit de mesure autour du seuil

from ..config import (DOSE_MAX_MM, MARGE_CRITIQUE, PLAGES, PLUIE_REPORT_MM, PROFONDEUR_RACINAIRE_MM,
                      TEMP_CHALEUR_C)


@dataclass
class Etat:
    humidite_sol: float | None
    seuil: float
    seuil_haut: float
    temperature: float | None = None
    pluie_prevue_48h: float | None = None
    tmax_prevue_48h: float | None = None
    action_precedente: str | None = None


@dataclass
class Decision:
    action: str
    dose_mm: float
    justification: str
    alertes: list[dict] = field(default_factory=list)


def valeur_plausible(type_capteur: str, valeur: float) -> bool:
    bas, haut = PLAGES.get(type_capteur, (float("-inf"), float("inf")))
    return bas <= valeur <= haut


def dose_irrigation(humidite: float, seuil_haut: float) -> float:
    """Dose (mm) pour remonter la teneur en eau jusqu'au seuil haut sur la zone racinaire."""
    manque = max(0.0, seuil_haut - humidite) / 100 * PROFONDEUR_RACINAIRE_MM
    return round(min(DOSE_MAX_MM, manque), 1)


def evaluer(e: Etat) -> Decision:
    alertes: list[dict] = []

    temp_max = max([t for t in (e.temperature, e.tmax_prevue_48h) if t is not None], default=None)
    if temp_max is not None and temp_max >= TEMP_CHALEUR_C:
        mesuree = e.temperature is not None and e.temperature >= TEMP_CHALEUR_C
        alertes.append({
            "type": "forte_chaleur", "gravite": "moyenne",
            "message": (f"Forte chaleur mesurée : {e.temperature:.1f} °C" if mesuree
                        else f"Forte chaleur prévue sous 48 h : {e.tmax_prevue_48h:.1f} °C"),
        })

    if e.humidite_sol is None:
        return Decision("indeterminee", 0.0, "Aucune mesure d'humidité du sol valide : recommandation impossible.",
                        alertes)

    critique = e.seuil * (1 - MARGE_CRITIQUE)
    if e.humidite_sol < critique:
        alertes.append({
            "type": "sol_sec", "gravite": "haute",
            "message": f"Sol trop sec : {e.humidite_sol:.1f} %vol (seuil critique {critique:.1f} %vol)",
        })

    sous_seuil = e.humidite_sol < e.seuil or (
        e.action_precedente in ("irriguer", "reporter") and e.humidite_sol < e.seuil + HYSTERESIS)
    if not sous_seuil:
        return Decision("aucune", 0.0,
                        f"Humidité {e.humidite_sol:.1f} %vol au-dessus du seuil ({e.seuil:.1f} %vol).", alertes)

    pluie = e.pluie_prevue_48h
    if pluie is not None and pluie >= PLUIE_REPORT_MM:
        return Decision("reporter", 0.0,
                        f"Humidité {e.humidite_sol:.1f} %vol sous le seuil, mais {pluie:.1f} mm de pluie "
                        f"prévus sous 48 h : attendre la pluie.", alertes)

    dose = dose_irrigation(e.humidite_sol, e.seuil_haut)
    pluie_txt = "prévision indisponible" if pluie is None else f"{pluie:.1f} mm prévus sous 48 h"
    return Decision("irriguer", dose,
                    f"Humidité {e.humidite_sol:.1f} %vol sous le seuil ({e.seuil:.1f} %vol), {pluie_txt}. "
                    f"Apporter {dose:.0f} mm pour revenir à {e.seuil_haut:.1f} %vol.", alertes)
