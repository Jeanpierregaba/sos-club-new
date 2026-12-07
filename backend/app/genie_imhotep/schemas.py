"""Entrées et réponses du Championnat Génie Imhotep (spec 068).

Les réponses de l'encadrant et de l'équipe portent des noms et des contacts : elles ne servent jamais une route
publique, qui a ses propres schémas, sans identifiant de compte (`public.py`).
"""

from datetime import date, datetime
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.genie_imhotep.models import EtatInscriptionGenie

Texte = Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)]


# Éditions ------------------------------------------------------------------------------------------------------


class EditionGenieEntree(BaseModel):
    numero: int = Field(ge=2, le=99)
    annee_scolaire: Annotated[str, StringConstraints(pattern=r"^\d{4}-\d{4}$")]
    inscriptions_du: date | None = None
    inscriptions_au: date | None = None
    coup_envoi: datetime | None = None

    @model_validator(mode="after")
    def _coherente(self) -> EditionGenieEntree:
        debut, fin = (int(x) for x in self.annee_scolaire.split("-"))
        if fin != debut + 1:
            raise ValueError("L'année scolaire s'écrit « 2026-2027 ».")
        if (self.inscriptions_du is None) != (self.inscriptions_au is None):
            raise ValueError("Indique les deux dates des inscriptions, ou aucune.")
        if self.inscriptions_du and self.inscriptions_au and self.inscriptions_du > self.inscriptions_au:
            raise ValueError("La clôture des inscriptions vient après leur ouverture.")
        return self


class EditionGenieModification(BaseModel):
    """Seuls les champs envoyés changent."""

    version: int
    numero: int | None = Field(default=None, ge=2, le=99)
    annee_scolaire: Annotated[str, StringConstraints(pattern=r"^\d{4}-\d{4}$")] | None = None
    inscriptions_du: date | None = None
    inscriptions_au: date | None = None
    coup_envoi: datetime | None = None


class CompteursGenie(BaseModel):
    brouillons: int = 0
    envoyees: int = 0
    validees: int = 0
    a_corriger: int = 0


class EditionGenieAdmin(BaseModel):
    id: UUID
    numero: int
    annee_scolaire: str
    inscriptions_du: date | None
    inscriptions_au: date | None
    coup_envoi: datetime | None
    close_le: datetime | None
    ouverte: bool
    champion: str | None
    version: int
    # Inscriptions du périmètre du collaborateur.
    inscriptions: CompteursGenie


class EditionsGenieAdmin(BaseModel):
    editions: list[EditionGenieAdmin]


# Fiche du club -------------------------------------------------------------------------------------------------


class ParticipantGenieEntree(BaseModel):
    """Le nom, les prénoms et la classe viennent du compte de l'élève : toute autre valeur envoyée est ignorée."""

    eleve_id: UUID
    contact: Annotated[str, StringConstraints(strip_whitespace=True, max_length=30)] | None = None


class FicheGenieEntree(BaseModel):
    # Nulle à la création ; sinon, la version lue (contrôle de version).
    version: int | None = None
    commune: Texte | None = None
    chef_nom: Texte | None = None
    chef_prenom: Texte | None = None
    chef_telephone: Annotated[str, StringConstraints(strip_whitespace=True, max_length=30)] | None = None
    chef_email: Annotated[str, StringConstraints(strip_whitespace=True, max_length=254)] | None = None
    titulaires: list[ParticipantGenieEntree] = Field(default_factory=list, max_length=20)
    remplacants: list[ParticipantGenieEntree] = Field(default_factory=list, max_length=20)
    encadrants: list[UUID] = Field(default_factory=list, max_length=10)


class EnvoiGenieEntree(BaseModel):
    version: int
    attestation: bool


class ParticipantGenie(BaseModel):
    eleve_id: UUID
    # « Ancien membre » quand le compte est effacé (spec 063).
    nom: str
    prenoms: str
    classe: str | None
    pseudonyme: str | None
    contact: str | None
    # Faux quand l'élève a quitté le club depuis : à remplacer.
    membre: bool


class EncadrantGenie(BaseModel):
    encadreur_id: UUID
    nom: str
    prenoms: str
    telephone: str | None
    # Faux quand l'encadrant n'est plus rattaché au club.
    rattache: bool


class FicheGenie(BaseModel):
    id: UUID
    etat: EtatInscriptionGenie
    version: int
    commune: str | None
    chef_nom: str | None
    chef_prenom: str | None
    chef_telephone: str | None
    chef_email: str | None
    titulaires: list[ParticipantGenie]
    remplacants: list[ParticipantGenie]
    encadrants: list[EncadrantGenie]
    attestee_le: datetime | None
    envoyee_le: datetime | None
    envoyee_par: str | None
    decide_le: datetime | None
    motif: str | None


class EditionGenieClub(BaseModel):
    id: UUID
    numero: int
    annee_scolaire: str
    inscriptions_du: date | None
    inscriptions_au: date | None
    coup_envoi: datetime | None
    ouverte: bool
    close: bool


class MembreGenieChoix(BaseModel):
    eleve_id: UUID
    nom: str
    prenoms: str
    classe: str
    pseudonyme: str


class EncadrantGenieChoix(BaseModel):
    encadreur_id: UUID
    nom: str
    prenoms: str
    telephone: str | None


class ClubGenie(BaseModel):
    id: UUID
    nom: str
    etablissement: str
    prefecture: str | None
    localite: str | None
    dre: str


class VueGenieClub(BaseModel):
    edition: EditionGenieClub | None
    # Vrai quand l'encadrant peut enregistrer la fiche : inscriptions ouvertes, ou renvoi à corriger.
    modifiable: bool
    club: ClubGenie
    inscription: FicheGenie | None
    membres: list[MembreGenieChoix]
    encadrants: list[EncadrantGenieChoix]


# Côté équipe ---------------------------------------------------------------------------------------------------


class InscriptionGenieResume(BaseModel):
    id: UUID
    club_id: UUID
    club: str
    etablissement: str
    dre: str
    etat: EtatInscriptionGenie
    titulaires: int
    remplacants: int
    encadrants: int
    envoyee_le: datetime | None
    # Élèves ou encadrants partis du club depuis l'inscription.
    signalements: int


class InscriptionsGenieAdmin(BaseModel):
    inscriptions: list[InscriptionGenieResume]


class InscriptionGenieAdmin(FicheGenie):
    edition_id: UUID
    club: ClubGenie
    signalements: int


class DecisionGenieEntree(BaseModel):
    version: int


class RenvoiGenieEntree(BaseModel):
    version: int
    motif: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=500)]
