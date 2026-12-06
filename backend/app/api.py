"""Routes REST de la plateforme (/api/...)."""
from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import case, delete, func, select
from sqlalchemy.orm import Session

from .config import MARGE_CRITIQUE, METEO_REGLES
from .db import get_db
from .models import Alerte, Capteur, Exploitation, Irrigation, Mesure, Parcelle, Recommandation, Rendement
from .services import ia, meteo, moteur

router = APIRouter(prefix="/api")


# ---------- Schémas d'entrée ----------
class MesureIn(BaseModel):
    horodatage: datetime
    valeur: float
    capteur_id: int | None = None
    parcelle: str | None = Field(None, description="code du champ (NE, SE, NW, SW)")
    type: str | None = Field(None, description="humidite_sol | temperature_air | humidite_air | pluie")


class LotMesures(BaseModel):
    mesures: list[MesureIn]


class IrrigationIn(BaseModel):
    parcelle: str
    date: datetime
    dose_mm: float = Field(gt=0, le=200)
    methode: str = "Pivot central"


class SeuilsIn(BaseModel):
    seuil_humidite: float = Field(ge=10, le=50)
    seuil_haut: float = Field(ge=10, le=55)


# ---------- Utilitaires ----------
def _parcelle(db: Session, id_: int) -> Parcelle:
    p = db.get(Parcelle, id_)
    if not p:
        raise HTTPException(404, "Parcelle introuvable")
    return p


def _reco_dict(r: Recommandation | None):
    if not r:
        return None
    return {"id": r.id, "date": r.date, "action": r.action, "dose_mm": r.dose_mm, "justification": r.justification}


def _alerte_dict(a: Alerte, codes: dict):
    return {"id": a.id, "parcelle_id": a.parcelle_id, "parcelle": codes.get(a.parcelle_id), "type": a.type,
            "gravite": a.gravite, "message": a.message, "date": a.date, "acquittee": a.acquittee,
            "resolue_le": a.resolue_le, "active": a.resolue_le is None}


def _etat_parcelle(db: Session, p: Parcelle, maintenant: datetime | None, prev: dict | None):
    vals = {}
    for t in ("humidite_sol", "temperature_air", "humidite_air"):
        v, h = moteur.derniere_valeur(db, p.id, t, maintenant) if maintenant else (None, None)
        vals[t] = v
    pluie_24h = 0.0
    if maintenant:
        pluie_24h = db.scalar(
            select(func.coalesce(func.sum(Mesure.valeur), 0)).join(Capteur, Capteur.id == Mesure.capteur_id)
            .where(Capteur.parcelle_id == p.id, Capteur.type == "pluie", Mesure.valide.is_(True),
                   Mesure.horodatage > maintenant - timedelta(hours=24), Mesure.horodatage <= maintenant)) or 0.0
    reco = db.scalar(select(Recommandation).where(Recommandation.parcelle_id == p.id)
                     .order_by(Recommandation.date.desc()).limit(1))
    nb_alertes = db.scalar(select(func.count(Alerte.id)).where(Alerte.parcelle_id == p.id,
                                                              Alerte.resolue_le.is_(None))) or 0
    eau = db.scalar(select(func.coalesce(func.sum(Irrigation.dose_mm), 0)).where(Irrigation.parcelle_id == p.id)) or 0
    hum = vals["humidite_sol"]
    critique = p.seuil_humidite * (1 - MARGE_CRITIQUE)
    statut = "inconnu" if hum is None else "critique" if hum < critique else "sec" if hum < p.seuil_humidite else "ok"
    risque = None
    if maintenant and prev:
        try:
            risque = ia.risque_stress(db, p, maintenant, prev)
        except Exception:  # le modèle ne doit jamais bloquer le tableau de bord
            risque = None
    return {
        "id": p.id, "code": p.code, "nom": p.nom, "culture": p.culture, "surface_ha": p.surface_ha,
        "type_sol": p.type_sol, "strategie": p.strategie, "methode_irrigation": p.methode_irrigation,
        "seuil_humidite": p.seuil_humidite, "seuil_haut": p.seuil_haut, "seuil_critique": round(critique, 1),
        "humidite_sol": hum, "temperature_air": vals["temperature_air"], "humidite_air": vals["humidite_air"],
        "pluie_24h": round(float(pluie_24h), 1), "eau_apportee_mm": round(float(eau), 1),
        "statut": statut, "recommandation": _reco_dict(reco), "alertes_actives": nb_alertes,
        "risque_stress": risque,
        "capteurs": [{"id": c.id, "type": c.type, "unite": c.unite, "statut": c.statut,
                      "derniere_mesure": c.derniere_mesure} for c in p.capteurs],
    }


# ---------- Exploitation et parcelles ----------
@router.get("/exploitations")
def exploitations(db: Session = Depends(get_db)):
    return [{"id": e.id, "nom": e.nom, "localisation": e.localisation, "latitude": e.latitude,
             "longitude": e.longitude, "climat": e.climat, "nb_parcelles": len(e.parcelles)}
            for e in db.scalars(select(Exploitation))]


@router.get("/parcelles")
def parcelles(db: Session = Depends(get_db)):
    maintenant = moteur.maintenant_simule(db)
    prev = moteur.prevision(db, maintenant) if maintenant else None
    return [_etat_parcelle(db, p, maintenant, prev) for p in db.scalars(select(Parcelle).order_by(Parcelle.id))]


@router.get("/parcelles/{id_}")
def parcelle(id_: int, db: Session = Depends(get_db)):
    maintenant = moteur.maintenant_simule(db)
    prev = moteur.prevision(db, maintenant) if maintenant else None
    return _etat_parcelle(db, _parcelle(db, id_), maintenant, prev)


@router.patch("/parcelles/{id_}/seuils")
def modifier_seuils(id_: int, s: SeuilsIn, db: Session = Depends(get_db)):
    if s.seuil_haut <= s.seuil_humidite:
        raise HTTPException(422, "Le seuil haut doit être supérieur au seuil d'irrigation")
    p = _parcelle(db, id_)
    p.seuil_humidite, p.seuil_haut = s.seuil_humidite, s.seuil_haut
    maintenant = moteur.maintenant_simule(db)
    if maintenant:  # recalcul immédiat avec les nouveaux seuils
        last = db.scalar(select(Recommandation).where(Recommandation.parcelle_id == p.id)
                         .order_by(Recommandation.date.desc()).limit(1))
        if last and last.date == maintenant:
            db.delete(last)
            db.flush()
        moteur.evaluer_parcelle(db, p, maintenant)
    db.commit()
    return {"ok": True, "seuil_humidite": p.seuil_humidite, "seuil_haut": p.seuil_haut}


@router.get("/parcelles/{id_}/mesures")
def mesures(id_: int, heures: int = Query(168, ge=1, le=24 * 200), db: Session = Depends(get_db)):
    """Séries temporelles (une ligne par heure) pour les graphiques."""
    _parcelle(db, id_)
    maintenant = moteur.maintenant_simule(db)
    if not maintenant:
        return []
    rows = db.execute(
        select(Capteur.type, Mesure.horodatage, Mesure.valeur).join(Capteur, Capteur.id == Mesure.capteur_id)
        .where(Capteur.parcelle_id == id_, Mesure.valide.is_(True),
               Mesure.horodatage > maintenant - timedelta(hours=heures))
        .order_by(Mesure.horodatage)).all()
    pas = 1 if heures <= 24 * 14 else 6        # au-delà de 2 semaines : 1 point toutes les 6 h
    series: dict[datetime, dict] = {}
    for t, h, v in rows:
        cle = h.replace(hour=h.hour - h.hour % pas, minute=0, second=0, microsecond=0)
        d = series.setdefault(cle, {"horodatage": cle})
        if t == "pluie":
            d[t] = round(d.get(t, 0) + v, 1)
        else:
            d.setdefault("_" + t, []).append(v)
    for d in series.values():
        for t in ("humidite_sol", "temperature_air", "humidite_air"):
            l = d.pop("_" + t, None)
            if l:
                d[t] = round(sum(l) / len(l), 2)
    irr = db.execute(select(Irrigation.date, Irrigation.dose_mm).where(
        Irrigation.parcelle_id == id_, Irrigation.date > maintenant - timedelta(hours=heures))).all()
    for date, dose in irr:
        cle = date.replace(hour=date.hour - date.hour % pas, minute=0, second=0, microsecond=0)
        if cle in series:
            series[cle]["irrigation"] = dose
    return list(series.values())


@router.get("/parcelles/{id_}/recommandations")
def recommandations_parcelle(id_: int, limite: int = 50, db: Session = Depends(get_db)):
    _parcelle(db, id_)
    return [_reco_dict(r) for r in db.scalars(select(Recommandation).where(Recommandation.parcelle_id == id_)
                                              .order_by(Recommandation.date.desc()).limit(limite))]


# ---------- Mesures (simulateur / capteurs) ----------
@router.post("/mesures")
def recevoir_mesures(lot: LotMesures, db: Session = Depends(get_db)):
    return moteur.ingerer(db, [m.model_dump() for m in lot.mesures])


@router.post("/irrigations")
def enregistrer_irrigation(i: IrrigationIn, db: Session = Depends(get_db)):
    p = db.scalar(select(Parcelle).where(Parcelle.code == i.parcelle))
    if not p:
        raise HTTPException(404, "Parcelle inconnue")
    db.add(Irrigation(parcelle_id=p.id, date=i.date, dose_mm=i.dose_mm, methode=i.methode))
    db.commit()
    return {"ok": True}


# ---------- Alertes et recommandations ----------
@router.get("/alertes")
def alertes(actives: bool | None = None, parcelle_id: int | None = None, limite: int = 200,
            db: Session = Depends(get_db)):
    q = select(Alerte).order_by(Alerte.date.desc()).limit(limite)
    if actives is True:
        q = q.where(Alerte.resolue_le.is_(None))
    elif actives is False:
        q = q.where(Alerte.resolue_le.is_not(None))
    if parcelle_id:
        q = q.where(Alerte.parcelle_id == parcelle_id)
    codes = {p.id: p.code for p in db.scalars(select(Parcelle))}
    return [_alerte_dict(a, codes) for a in db.scalars(q)]


@router.post("/alertes/{id_}/acquitter")
def acquitter(id_: int, db: Session = Depends(get_db)):
    a = db.get(Alerte, id_)
    if not a:
        raise HTTPException(404, "Alerte introuvable")
    a.acquittee = True
    db.commit()
    return {"ok": True}


@router.get("/recommandations")
def recommandations(limite: int = 100, db: Session = Depends(get_db)):
    codes = {p.id: p.code for p in db.scalars(select(Parcelle))}
    return [{**_reco_dict(r), "parcelle": codes.get(r.parcelle_id), "parcelle_id": r.parcelle_id}
            for r in db.scalars(select(Recommandation).order_by(Recommandation.date.desc()).limit(limite))]


# ---------- Météo ----------
@router.get("/meteo")
def meteo_route(db: Session = Depends(get_db)):
    e = db.scalar(select(Exploitation).limit(1))
    maintenant = moteur.maintenant_simule(db)
    return {
        "regles": METEO_REGLES,
        "simulee": meteo.prevision_replay(maintenant, jours=3) if maintenant else None,
        "reelle": meteo.prevision_open_meteo(e.latitude, e.longitude) if e else None,
    }


# ---------- Statistiques, historique, IA ----------
@router.get("/statistiques")
def statistiques(db: Session = Depends(get_db)):
    maintenant = moteur.maintenant_simule(db)
    debut = db.scalar(select(func.min(Mesure.horodatage)))
    par = []
    for p in db.scalars(select(Parcelle).order_by(Parcelle.id)):
        eau = db.scalar(select(func.coalesce(func.sum(Irrigation.dose_mm), 0)).where(Irrigation.parcelle_id == p.id))
        nb_irr = db.scalar(select(func.count(Irrigation.id)).where(Irrigation.parcelle_id == p.id))
        hum = db.execute(select(func.avg(Mesure.valeur), func.count(Mesure.id),
                                func.sum(case((Mesure.valeur < p.seuil_humidite, 1), else_=0)))
                         .join(Capteur, Capteur.id == Mesure.capteur_id)
                         .where(Capteur.parcelle_id == p.id, Capteur.type == "humidite_sol",
                                Mesure.valide.is_(True))).first()
        pluie = db.scalar(select(func.coalesce(func.sum(Mesure.valeur), 0)).join(Capteur, Capteur.id == Mesure.capteur_id)
                          .where(Capteur.parcelle_id == p.id, Capteur.type == "pluie", Mesure.valide.is_(True)))
        nb_al = db.scalar(select(func.count(Alerte.id)).where(Alerte.parcelle_id == p.id))
        recos = dict(db.execute(select(Recommandation.action, func.count(Recommandation.id))
                                .where(Recommandation.parcelle_id == p.id).group_by(Recommandation.action)).all())
        moy, n, sous = hum if hum else (None, 0, 0)
        par.append({
            "code": p.code, "culture": p.culture, "strategie": p.strategie,
            "eau_apportee_mm": round(float(eau or 0), 1), "nb_irrigations": nb_irr,
            "volume_m3": round(float(eau or 0) * p.surface_ha * 10, 0),
            "pluie_mm": round(float(pluie or 0), 1), "humidite_moyenne": round(float(moy), 2) if moy else None,
            "temps_sous_seuil_pct": round(100 * float(sous or 0) / n, 1) if n else None,
            "nb_alertes": nb_al, "recommandations": recos,
        })
    return {
        "maintenant": maintenant, "debut_saison": debut,
        "jours_ecoules": (maintenant - debut).days if maintenant and debut else 0,
        "nb_mesures": db.scalar(select(func.count(Mesure.id))),
        "nb_mesures_rejetees": db.scalar(select(func.count(Mesure.id)).where(Mesure.valide.is_(False))),
        "alertes_actives": db.scalar(select(func.count(Alerte.id)).where(Alerte.resolue_le.is_(None))),
        "parcelles": par,
    }


@router.get("/historique/rendements")
def historique_rendements(db: Session = Depends(get_db)):
    codes = {p.id: p.code for p in db.scalars(select(Parcelle))}
    return [{"saison": r.saison, "champ": codes[r.parcelle_id], "culture": r.culture,
             "rendement_t_ha": r.rendement_t_ha, "irrigation_mm": r.irrigation_mm, "pluie_mm": r.pluie_mm,
             "jours_stress": r.jours_stress}
            for r in db.scalars(select(Rendement).order_by(Rendement.saison, Rendement.parcelle_id))]


@router.get("/historique/irrigations")
def historique_irrigations(db: Session = Depends(get_db)):
    codes = {p.id: p.code for p in db.scalars(select(Parcelle))}
    return [{"date": i.date, "champ": codes[i.parcelle_id], "dose_mm": i.dose_mm, "methode": i.methode}
            for i in db.scalars(select(Irrigation).order_by(Irrigation.date.desc()))]


@router.get("/ia/rapport")
def rapport_ia():
    r = ia.rapport()
    if not r:
        raise HTTPException(404, "Modèles non entraînés : lancez  python ml/train.py")
    return r


# ---------- Simulation ----------
@router.get("/simulation")
def etat_simulation(db: Session = Depends(get_db)):
    return {"maintenant": moteur.maintenant_simule(db), "debut": db.scalar(select(func.min(Mesure.horodatage))),
            "nb_mesures": db.scalar(select(func.count(Mesure.id)))}


@router.post("/simulation/reinitialiser")
def reinitialiser(db: Session = Depends(get_db)):
    for m in (Mesure, Recommandation, Alerte, Irrigation):
        db.execute(delete(m))
    for c in db.scalars(select(Capteur)):
        c.derniere_mesure, c.statut = None, "ok"
    db.commit()
    return {"ok": True}
