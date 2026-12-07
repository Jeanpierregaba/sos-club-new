"""Entrées et réponses du Championnat Génie Imhotep (spec 068).

Les réponses de l'encadrant et de l'équipe portent des noms et des contacts : elles ne servent jamais une route
publique, qui a ses propres schémas, sans identifiant de compte (`public.py`).
"""

from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.genie_imhotep.models import Etape, EtatInscriptionGenie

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


# Résultats (équipe) --------------------------------------------------------------------------------------------

Points = Annotated[int, Field(ge=0, le=9999)]


class RencontreGenieEntree(BaseModel):
    etape: Etape
    groupe: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] | None = None
    joue_le: date | None = None
    club_a_id: UUID
    club_b_id: UUID
    points_a: Points
    points_b: Points
    # Lu seulement en cas d'égalité : sinon, le gagnant est celui qui a le plus de points.
    gagnant_id: UUID | None = None

    @model_validator(mode="after")
    def _deux_clubs(self) -> RencontreGenieEntree:
        if self.club_a_id == self.club_b_id:
            raise ValueError("Une rencontre oppose deux clubs différents.")
        return self


class RencontreGenieModification(BaseModel):
    version: int
    points_a: Points
    points_b: Points
    gagnant_id: UUID | None = None
    groupe: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] | None = None
    joue_le: date | None = None


class ClubRencontreGenie(BaseModel):
    id: UUID
    nom: str
    etablissement: str
    dre: str


class RencontreGenieAdmin(BaseModel):
    id: UUID
    etape: Etape
    groupe: str | None
    dre_code: str | None
    joue_le: date | None
    club_a: ClubRencontreGenie
    club_b: ClubRencontreGenie
    points_a: int
    points_b: int
    gagnant_id: UUID
    version: int


class QualificationGenieEntree(BaseModel):
    etape: Etape
    club_id: UUID
    motif: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=300)]


class QualificationGenieAdmin(BaseModel):
    id: UUID
    etape: Etape
    club: ClubRencontreGenie
    motif: str
    le: datetime


class ClubResultatGenie(ClubRencontreGenie):
    # L'étape que le club doit encore jouer ; nulle s'il est éliminé, ou champion.
    a_jouer: Etape | None


class ResultatsGenieAdmin(BaseModel):
    rencontres: list[RencontreGenieAdmin]
    qualifications: list[QualificationGenieAdmin]
    clubs: list[ClubResultatGenie]


class ClotureGenieEntree(BaseModel):
    version: int


class PrimeGenieEntree(BaseModel):
    eleve_id: UUID
    distinction: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=120)]
    rang: int = Field(default=1, ge=1, le=20)


class CandidatPrimeGenie(BaseModel):
    eleve_id: UUID
    nom: str
    pseudonyme: str
    club: str


class PrimeGenieAdmin(CandidatPrimeGenie):
    id: UUID
    distinction: str
    rang: int


class PrimesGenieAdmin(BaseModel):
    primes: list[PrimeGenieAdmin]
    candidats: list[CandidatPrimeGenie]


# Public : aucun identifiant, aucun nom ni contact --------------------------------------------------------------


class ClubGeniePublic(BaseModel):
    nom: str
    etablissement: str
    dre: str


class RencontreGeniePublic(BaseModel):
    etape: Etape
    groupe: str | None
    joue_le: date | None
    club_a: ClubGeniePublic
    club_b: ClubGeniePublic
    points_a: int
    points_b: int
    gagnant: Literal["a", "b"]


class QualificationGeniePublic(BaseModel):
    etape: Etape
    club: ClubGeniePublic


class PrimeGeniePublic(BaseModel):
    # Le pseudonyme, ou rien s'il s'est opposé aux classements ou si son compte est effacé : le site affiche alors
    # « Un élève de <établissement> » dans la langue de la page.
    joueur: str | None
    etablissement: str
    club: str | None
    distinction: str
    rang: int


class EditionGenieResumePublic(BaseModel):
    numero: int
    annee_scolaire: str
    coup_envoi: datetime | None
    close: bool
    champion: ClubGeniePublic | None


class EditionsGeniePublic(BaseModel):
    editions: list[EditionGenieResumePublic]


class EditionGeniePublic(EditionGenieResumePublic):
    inscriptions_du: date | None
    inscriptions_au: date | None
    clubs: list[ClubGeniePublic]
    rencontres: list[RencontreGeniePublic]
    qualifications: list[QualificationGeniePublic]
    primes: list[PrimeGeniePublic]
