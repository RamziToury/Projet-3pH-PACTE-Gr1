"""Tests du moteur de règles : python -m pytest backend/tests (depuis la racine)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.regles import Etat, dose_irrigation, evaluer, valeur_plausible  # noqa: E402


def etat(**kw):
    base = dict(humidite_sol=30.0, seuil=28.0, seuil_haut=34.4, temperature=25.0,
                pluie_prevue_48h=0.0, tmax_prevue_48h=30.0)
    base.update(kw)
    return Etat(**base)


def test_aucune_action_au_dessus_du_seuil():
    d = evaluer(etat())
    assert d.action == "aucune" and d.dose_mm == 0 and d.alertes == []


def test_irriguer_sous_le_seuil_sans_pluie():
    d = evaluer(etat(humidite_sol=26.0))
    assert d.action == "irriguer"
    assert d.dose_mm == dose_irrigation(26.0, 34.4) > 0


def test_reporter_si_pluie_prevue():
    d = evaluer(etat(humidite_sol=26.0, pluie_prevue_48h=12.0))
    assert d.action == "reporter"


def test_alerte_sol_sec_sous_le_seuil_critique():
    d = evaluer(etat(humidite_sol=24.0))
    assert any(a["type"] == "sol_sec" and a["gravite"] == "haute" for a in d.alertes)


def test_alerte_forte_chaleur_mesuree_ou_prevue():
    assert any(a["type"] == "forte_chaleur" for a in evaluer(etat(temperature=36.2)).alertes)
    assert any(a["type"] == "forte_chaleur" for a in evaluer(etat(tmax_prevue_48h=37.0)).alertes)


def test_sans_mesure_de_sol_recommandation_indeterminee():
    assert evaluer(etat(humidite_sol=None)).action == "indeterminee"


def test_hysteresis_evite_les_oscillations():
    # Juste au-dessus du seuil après une recommandation d'irrigation : on reste en « irriguer »
    assert evaluer(etat(humidite_sol=28.2, action_precedente="irriguer")).action == "irriguer"
    assert evaluer(etat(humidite_sol=28.2, action_precedente="aucune")).action == "aucune"


def test_dose_plafonnee():
    assert dose_irrigation(15.0, 34.4) == 35.0


def test_plages_physiques():
    assert valeur_plausible("humidite_sol", 29.0)
    assert not valeur_plausible("humidite_sol", -9999)
    assert not valeur_plausible("temperature_air", 71.3)
    assert not valeur_plausible("humidite_air", 120)
