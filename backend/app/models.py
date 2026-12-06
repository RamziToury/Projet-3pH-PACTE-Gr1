"""Modèle de données (identique au rapport Go/noGo)."""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class Exploitation(Base):
    __tablename__ = "exploitation"
    id: Mapped[int] = mapped_column(primary_key=True)
    nom: Mapped[str] = mapped_column(String(120))
    localisation: Mapped[str] = mapped_column(String(160))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    climat: Mapped[str] = mapped_column(String(120))
    parcelles: Mapped[list["Parcelle"]] = relationship(back_populates="exploitation")


class Parcelle(Base):
    __tablename__ = "parcelle"
    id: Mapped[int] = mapped_column(primary_key=True)
    exploitation_id: Mapped[int] = mapped_column(ForeignKey("exploitation.id"))
    code: Mapped[str] = mapped_column(String(10), unique=True)
    nom: Mapped[str] = mapped_column(String(80))
    surface_ha: Mapped[float] = mapped_column(Float)
    culture: Mapped[str] = mapped_column(String(40))
    type_sol: Mapped[str] = mapped_column(String(80))
    strategie: Mapped[str] = mapped_column(String(60))
    methode_irrigation: Mapped[str] = mapped_column(String(60))
    seuil_humidite: Mapped[float] = mapped_column(Float)   # seuil bas (%vol) : déclenche l'irrigation
    seuil_haut: Mapped[float] = mapped_column(Float)       # niveau visé après irrigation
    exploitation: Mapped[Exploitation] = relationship(back_populates="parcelles")
    capteurs: Mapped[list["Capteur"]] = relationship(back_populates="parcelle")


class Capteur(Base):
    __tablename__ = "capteur"
    id: Mapped[int] = mapped_column(primary_key=True)
    parcelle_id: Mapped[int] = mapped_column(ForeignKey("parcelle.id"))
    type: Mapped[str] = mapped_column(String(30))
    profondeur_cm: Mapped[int | None] = mapped_column(Integer, nullable=True)
    unite: Mapped[str] = mapped_column(String(10))
    statut: Mapped[str] = mapped_column(String(20), default="ok")   # ok | suspect | hors_service
    derniere_mesure: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    parcelle: Mapped[Parcelle] = relationship(back_populates="capteurs")


class Mesure(Base):
    __tablename__ = "mesure"
    id: Mapped[int] = mapped_column(primary_key=True)
    capteur_id: Mapped[int] = mapped_column(ForeignKey("capteur.id"))
    horodatage: Mapped[datetime] = mapped_column(DateTime)
    valeur: Mapped[float] = mapped_column(Float)
    valide: Mapped[bool] = mapped_column(Boolean, default=True)
    __table_args__ = (Index("ix_mesure_capteur_date", "capteur_id", "horodatage"),)


class Recommandation(Base):
    __tablename__ = "recommandation"
    id: Mapped[int] = mapped_column(primary_key=True)
    parcelle_id: Mapped[int] = mapped_column(ForeignKey("parcelle.id"))
    date: Mapped[datetime] = mapped_column(DateTime)
    action: Mapped[str] = mapped_column(String(30))        # irriguer | reporter | aucune | indeterminee
    dose_mm: Mapped[float] = mapped_column(Float, default=0)
    justification: Mapped[str] = mapped_column(Text)


class Alerte(Base):
    __tablename__ = "alerte"
    id: Mapped[int] = mapped_column(primary_key=True)
    parcelle_id: Mapped[int] = mapped_column(ForeignKey("parcelle.id"))
    capteur_id: Mapped[int | None] = mapped_column(ForeignKey("capteur.id"), nullable=True)
    type: Mapped[str] = mapped_column(String(30))          # sol_sec | forte_chaleur | capteur_suspect | capteur_hors_service
    gravite: Mapped[str] = mapped_column(String(10))       # haute | moyenne | technique
    message: Mapped[str] = mapped_column(Text)
    date: Mapped[datetime] = mapped_column(DateTime)
    acquittee: Mapped[bool] = mapped_column(Boolean, default=False)
    resolue_le: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class Irrigation(Base):
    __tablename__ = "irrigation"
    id: Mapped[int] = mapped_column(primary_key=True)
    parcelle_id: Mapped[int] = mapped_column(ForeignKey("parcelle.id"))
    date: Mapped[datetime] = mapped_column(DateTime)
    dose_mm: Mapped[float] = mapped_column(Float)
    methode: Mapped[str] = mapped_column(String(60))


class Rendement(Base):
    __tablename__ = "rendement"
    id: Mapped[int] = mapped_column(primary_key=True)
    parcelle_id: Mapped[int] = mapped_column(ForeignKey("parcelle.id"))
    saison: Mapped[int] = mapped_column(Integer)
    culture: Mapped[str] = mapped_column(String(40))
    rendement_t_ha: Mapped[float] = mapped_column(Float)
    irrigation_mm: Mapped[float] = mapped_column(Float)
    pluie_mm: Mapped[float] = mapped_column(Float)
    jours_stress: Mapped[int] = mapped_column(Integer)
