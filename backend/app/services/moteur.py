"""Orchestration : réception des mesures, contrôle qualité, application des règles, alertes."""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import MARGE_CRITIQUE, METEO_REGLES, SILENCE_CAPTEUR_H
from ..models import Alerte, Capteur, Exploitation, Mesure, Parcelle, Recommandation
from . import meteo
from .regles import HYSTERESIS, Etat, evaluer, valeur_plausible


def maintenant_simule(db: Session) -> datetime | None:
    """Date courante de la plateforme = horodatage de la dernière mesure reçue."""
    return db.scalar(select(func.max(Capteur.derniere_mesure)))


def _alerte_ouverte(db: Session, parcelle_id: int, type_: str, capteur_id: int | None = None) -> Alerte | None:
    q = select(Alerte).where(Alerte.parcelle_id == parcelle_id, Alerte.type == type_, Alerte.resolue_le.is_(None))
    if capteur_id is not None:
        q = q.where(Alerte.capteur_id == capteur_id)
    return db.scalar(q.limit(1))


def _ouvrir(db, parcelle_id, type_, gravite, message, date, capteur_id=None):
    if not _alerte_ouverte(db, parcelle_id, type_, capteur_id):
        db.add(Alerte(parcelle_id=parcelle_id, capteur_id=capteur_id, type=type_, gravite=gravite,
                      message=message, date=date))
        db.flush()


def _resoudre(db, parcelle_id, type_, date, capteur_id=None):
    a = _alerte_ouverte(db, parcelle_id, type_, capteur_id)
    if a:
        a.resolue_le = date


def derniere_valeur(db: Session, parcelle_id: int, type_: str, avant: datetime, max_age_h: int = 24):
    q = (select(Mesure.valeur, Mesure.horodatage).join(Capteur, Capteur.id == Mesure.capteur_id)
         .where(Capteur.parcelle_id == parcelle_id, Capteur.type == type_, Mesure.valide.is_(True),
                Mesure.horodatage <= avant, Mesure.horodatage > avant - timedelta(hours=max_age_h))
         .order_by(Mesure.horodatage.desc()).limit(1))
    row = db.execute(q).first()
    return (row[0], row[1]) if row else (None, None)


def prevision(db: Session, maintenant: datetime) -> dict:
    if METEO_REGLES == "open-meteo":
        e = db.scalar(select(Exploitation).limit(1))
        return meteo.prevision_open_meteo(e.latitude, e.longitude)
    return meteo.prevision_replay(maintenant)


def evaluer_parcelle(db: Session, p: Parcelle, maintenant: datetime, prev: dict | None = None) -> Recommandation:
    prev = prev or prevision(db, maintenant)
    hum, _ = derniere_valeur(db, p.id, "humidite_sol", maintenant)
    temp, _ = derniere_valeur(db, p.id, "temperature_air", maintenant, max_age_h=3)
    derniere = db.scalar(select(Recommandation).where(Recommandation.parcelle_id == p.id)
                         .order_by(Recommandation.date.desc()).limit(1))
    decision = evaluer(Etat(humidite_sol=hum, seuil=p.seuil_humidite, seuil_haut=p.seuil_haut, temperature=temp,
                            pluie_prevue_48h=prev.get("pluie_48h_mm"), tmax_prevue_48h=prev.get("tmax_48h"),
                            action_precedente=derniere.action if derniere else None))

    types_actifs = {a["type"] for a in decision.alertes}
    for a in decision.alertes:
        _ouvrir(db, p.id, a["type"], a["gravite"], a["message"], maintenant)
    if "forte_chaleur" not in types_actifs:
        _resoudre(db, p.id, "forte_chaleur", maintenant)
    # Hystérésis : l'alerte « sol sec » ne se ferme que si l'humidité remonte nettement
    critique = p.seuil_humidite * (1 - MARGE_CRITIQUE)
    if "sol_sec" not in types_actifs and (hum is None or hum >= critique + HYSTERESIS):
        _resoudre(db, p.id, "sol_sec", maintenant)
    if derniere is None or derniere.action != decision.action or maintenant - derniere.date >= timedelta(hours=24):
        derniere = Recommandation(parcelle_id=p.id, date=maintenant, action=decision.action,
                                  dose_mm=decision.dose_mm, justification=decision.justification)
        db.add(derniere)
    else:  # même action : on met à jour la dose et la justification avec les dernières mesures
        derniere.dose_mm, derniere.justification = decision.dose_mm, decision.justification
    return derniere


def verifier_silences(db: Session, maintenant: datetime) -> None:
    """Capteur sans mesure depuis 24 h -> hors service (et retour à la normale quand il revient)."""
    limite = maintenant - timedelta(hours=SILENCE_CAPTEUR_H)
    for c in db.scalars(select(Capteur)):
        if c.derniere_mesure is None:
            continue
        if c.derniere_mesure < limite:
            if c.statut != "hors_service":
                c.statut = "hors_service"
            _ouvrir(db, c.parcelle_id, "capteur_hors_service", "technique",
                    f"Capteur {c.type} muet depuis le {c.derniere_mesure:%d/%m %H:%M}", maintenant, c.id)
        else:
            if c.statut == "hors_service":
                c.statut = "ok"
            _resoudre(db, c.parcelle_id, "capteur_hors_service", maintenant, c.id)


def ingerer(db: Session, mesures: list[dict]) -> dict:
    capteurs = {(c.parcelle.code, c.type): c for c in db.scalars(select(Capteur))}
    par_id = {c.id: c for c in capteurs.values()}
    rejetees, suspectes, touchees = 0, 0, set()
    objets = []
    for m in mesures:
        c = par_id.get(m.get("capteur_id")) if m.get("capteur_id") else capteurs.get((m.get("parcelle"), m.get("type")))
        if c is None:
            rejetees += 1
            continue
        h = m["horodatage"] if isinstance(m["horodatage"], datetime) else datetime.fromisoformat(m["horodatage"])
        v = float(m["valeur"])
        ok = valeur_plausible(c.type, v)
        objets.append(Mesure(capteur_id=c.id, horodatage=h, valeur=v, valide=ok))
        c.derniere_mesure = max(c.derniere_mesure or h, h)
        if ok:
            if c.statut == "suspect":
                c.statut = "ok"
            _resoudre(db, c.parcelle_id, "capteur_suspect", h, c.id)
        else:
            suspectes += 1
            c.statut = "suspect"
            db.flush()
            _ouvrir(db, c.parcelle_id, "capteur_suspect", "technique",
                    f"Valeur hors plage sur le capteur {c.type} : {v:g} {c.unite} (ignorée)", h, c.id)
        touchees.add(c.parcelle_id)
    db.add_all(objets)
    db.flush()

    maintenant = maintenant_simule(db)
    if maintenant and touchees:
        prev = prevision(db, maintenant)
        for p in db.scalars(select(Parcelle).where(Parcelle.id.in_(touchees))):
            evaluer_parcelle(db, p, maintenant, prev)
        verifier_silences(db, maintenant)
    db.commit()
    return {"recues": len(mesures), "enregistrees": len(objets), "rejetees": rejetees, "suspectes": suspectes,
            "maintenant": maintenant.isoformat() if maintenant else None}
