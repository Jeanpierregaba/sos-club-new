"""Schémas du module « Classement » (spec 079) : réservés au super-administrateur, qui voit les noms complets."""

from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.admin.schemas import MotifNet
from app.comptes.models import Role
from app.points.classements import Categorie, Periode
from app.points.gestion import LOT_MAX, EtatLigne, Geste
from app.validations.models import CauseDemande, Demandeur, TypeDemande


class LigneGestion(BaseModel):
    """Une personne (`utilisateur_id`) ou un club (`club_cible_id`). Un rang nul : hors du classement."""

    utilisateur_id: UUID | None
    club_cible_id: UUID | None
    prenom: str | None
    nom: str | None
    identifiant: str | None
    pseudonyme: str | None
    efface: bool
    masque: bool
    club_id: UUID | None
    club: str | None
    etablissement: str | None
    iesg: str | None
    dre_code: str
    dre: str
    points: float
    rang: int | None
    etat: EtatLigne
    cause: CauseDemande | None
    motif_place: str | None
    decide_le: datetime | None
    sortie_id: UUID | None
    sortie_version: int | None


class ClassementGestion(BaseModel):
    categorie: Categorie
    periode: Periode
    semestre: str | None
    lignes: list[LigneGestion]
    total: int
    par_page: int
    # Le nom des établissements et des clubs filtrés, par identifiant.
    noms: dict[UUID, str] = {}


class GesteEntree(BaseModel):
    geste: Geste
    utilisateur_id: UUID | None = None
    club_id: UUID | None = None
    motif: MotifNet

    @model_validator(mode="after")
    def _une_cible(self) -> GesteEntree:
        if (self.utilisateur_id is None) == (self.club_id is None):
            raise ValueError("Indique une personne ou un club")
        return self


class EffetDecision(BaseModel):
    rang_avant: int | None
    points_avant: float | None
    rang_apres: int | None
    points_apres: float | None


class DemandeClassement(BaseModel):
    id: UUID
    type: TypeDemande
    cause: CauseDemande | None
    motif: str | None
    par: Demandeur
    cree_le: datetime
    en_retard: bool
    version: int
    utilisateur_id: UUID | None
    club_id: UUID | None
    prenom: str | None
    nom: str | None
    identifiant: str | None
    role: Role | None
    pseudonyme: str | None
    club_nom: str | None
    montant: int | None
    mouvement_motif: str | None
    effet: EffetDecision


class DemandesClassement(BaseModel):
    elements: list[DemandeClassement]
    total: int
    par_page: int


class DemandeADecider(BaseModel):
    id: UUID
    version: Annotated[int, Field(ge=1)]


class LotClassementEntree(BaseModel):
    demandes: Annotated[list[DemandeADecider], Field(min_length=1, max_length=LOT_MAX)]
    valider: bool
    motif: MotifNet | None = None


class ErreurLot(BaseModel):
    id: UUID
    message: str


class BilanLot(BaseModel):
    traitees: int
    erreurs: list[ErreurLot]


class DecisionClassement(BaseModel):
    id: UUID
    quand: datetime
    action: str
    auteur_libelle: str | None
    details: dict[str, Any]
    concerne_id: UUID | None
    concerne_prenom: str | None
    concerne_nom: str | None
    concerne_pseudonyme: str | None
    concerne_profil: Role | None
    club_id: UUID | None
    club_nom: str | None
    dre_code: str | None


class DecisionsClassement(BaseModel):
    elements: list[DecisionClassement]
    total: int
    par_page: int


class ResumeClassement(BaseModel):
    a_valider: int
    en_retard: int
    eleves_a_valider: int
    derniere_verification: datetime | None
    verification_en_retard: bool
