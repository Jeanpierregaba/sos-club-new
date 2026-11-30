"""Schémas de la certification (spec 029) : « Ma certification » du joueur, la vérification publique et la
gestion par l'équipe."""

from datetime import date, datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.certification.models import EtatCertificat
from app.encadreurs.models import Fonction
from app.quiz.models import PLACES, PLACES_PAR_THEMATIQUE
from app.quiz.schemas import Vies

EtatPlace = Literal["verrouillee", "ouverte", "reussie", "bientot"]


# Le joueur --------------------------------------------------------------------------------------------------------


class Fascicule(BaseModel):
    id: UUID
    titre: str


class PlaceParcours(BaseModel):
    place: int
    # Spec 034 : 5 thématiques de 4 places (1 à 5), qui portent le nom du badge qu'elles délivrent.
    thematique: int
    thematique_nom: str
    etat: EtatPlace
    # Le quiz publié sur cette place ; nul s'il n'y en a pas (« bientôt », ou place réussie sur un quiz retiré).
    quiz_id: UUID | None
    titre: str | None
    description: str | None
    contenu_de_test: bool
    fascicule: Fascicule | None
    meilleur_score: int | None
    tentatives_restantes: int | None
    tentative_en_cours: UUID | None


class BadgeParcours(BaseModel):
    rang: int
    nom: str
    palier: int
    obtenu_le: datetime | None


class CertificatJoueur(BaseModel):
    numero: str
    etat: EtatCertificat
    delivre_le: datetime
    # Le club enregistré à la délivrance (élève affilié), et le choix de le montrer à la vérification publique.
    club: str | None
    afficher_club: bool


class ChoixClub(BaseModel):
    model_config = ConfigDict(extra="forbid")

    afficher: bool


class AcquisCertification(BaseModel):
    """Ce qu'un élève devenu restreint ou non membre garde (spec 053) : lecture seule."""

    badges: list[BadgeParcours]
    certificat: CertificatJoueur | None


class MaCertification(BaseModel):
    reussies: int
    places: list[PlaceParcours]
    badges: list[BadgeParcours]
    certificat: CertificatJoueur | None
    nb_questions: int
    seuil: int
    # Spec 048 : les vies du jour, communes aux quiz des jeux et à la certification.
    vies: Vies | None = None


# Public -----------------------------------------------------------------------------------------------------------


class TitulaireEleve(BaseModel):
    type: Literal["eleve"] = "eleve"
    pseudonyme: str
    club: str | None


class TitulaireEncadreur(BaseModel):
    type: Literal["encadreur"] = "encadreur"
    prenom: str
    initiale: str
    fonction: Fonction


class Verification(BaseModel):
    numero: str
    etat: EtatCertificat
    delivre_le: datetime
    titulaire: TitulaireEleve | TitulaireEncadreur
    # Le numéro qui remplace un certificat réémis.
    remplace_par: str | None


# Gestion ----------------------------------------------------------------------------------------------------------

NomBadge = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class ReglesEntree(BaseModel):
    model_config = ConfigDict(extra="forbid")

    noms: Annotated[list[NomBadge], Field(min_length=5, max_length=5)]
    paliers: Annotated[list[Annotated[int, Field(ge=1, le=PLACES)]], Field(min_length=5, max_length=5)]

    @model_validator(mode="after")
    def coherentes(self) -> Self:
        if any(a >= b for a, b in zip(self.paliers, self.paliers[1:], strict=False)):
            raise ValueError("Les paliers doivent être strictement croissants.")
        # Spec 034 : un badge par thématique de 4 quiz ; seuls les noms se règlent.
        attendus = list(range(PLACES_PAR_THEMATIQUE, PLACES + 1, PLACES_PAR_THEMATIQUE))
        if self.paliers != attendus:
            raise ValueError(f"Les badges se délivrent à la fin de chaque thématique : {attendus}.")
        if len({n.casefold() for n in self.noms}) != 5:
            raise ValueError("Deux badges portent le même nom.")
        return self


class ReglesSortie(BaseModel):
    version: int
    noms: list[str]
    paliers: list[int]
    cree_le: datetime


class HistoriqueRegles(BaseModel):
    en_cours: ReglesSortie
    versions: list[ReglesSortie]


class CertificatGestion(BaseModel):
    id: UUID
    numero: str
    etat: EtatCertificat
    role: str
    # Vue interne de l'équipe : le nom figé à la délivrance.
    titulaire: str
    utilisateur_id: UUID
    club: str | None
    delivre_le: datetime
    motif: str | None
    decide_le: datetime | None
    remplace_numero: str | None
    # Spec 049 : révoqué par la remise à zéro de l'ouverture ; il ne se réémet pas.
    archive: bool = False


class ListeCertificats(BaseModel):
    certificats: list[CertificatGestion]


class BadgeGestion(BaseModel):
    titulaire: str
    role: str
    nom: str
    palier: int
    obtenu_le: datetime


class ListeBadges(BaseModel):
    badges: list[BadgeGestion]


class Motif(BaseModel):
    model_config = ConfigDict(extra="forbid")

    motif: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


# Le suivi des certifications par l'équipe (spec 043) ---------------------------------------------------------------

EtatCandidat = Literal["en_cours", "inactif", "certifie"]
RoleCandidat = Literal["eleve", "encadreur"]


class FiltresCandidats(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dre: str | None = None
    club_id: UUID | None = None
    role: RoleCandidat | None = None
    etat: EtatCandidat | None = None
    recherche: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = None


class ClubCandidat(BaseModel):
    id: UUID
    nom: str


class CandidatCertification(BaseModel):
    id: UUID
    # Prénom et nom pour un collaborateur national ou un encadreur ; le pseudonyme d'un élève sinon (RULES).
    nom: str
    pseudonyme: str | None
    role: RoleCandidat
    ancien_eleve: bool
    club: ClubCandidat | None
    etablissement: str | None
    dre: str | None
    places_validees: int
    badges: list[int]
    # Nulle une fois les 20 places validées.
    place_en_cours: int | None
    tentatives_place: int
    tentatives: int
    debut: datetime
    derniere_activite: datetime
    certificat: str | None


class PageCandidats(BaseModel):
    total: int
    candidats: list[CandidatCertification]


class BadgeCompte(BaseModel):
    rang: int
    nom: str
    nombre: int


class TotauxCertification(BaseModel):
    candidats: int
    actifs_30_jours: int
    certifies: int
    badges: list[BadgeCompte]


class LigneEntonnoir(BaseModel):
    place: int
    quiz_publie: bool
    tentes: int
    reussis: int
    # Tentatives réussies sur tentatives terminées ; nul sans tentative terminée.
    taux_reussite: float | None
    # Nombre moyen de tentatives jusqu'à la réussite, réussite comprise ; nul sans réussite.
    tentatives_avant_reussite: float | None


class LigneDre(BaseModel):
    code: str
    dre: str
    candidats: int
    badges: int
    certifies: int


class LigneSemaine(BaseModel):
    debut: date
    candidats: int
    certifies: int


class StatistiquesCertification(BaseModel):
    totaux: TotauxCertification
    entonnoir: list[LigneEntonnoir]
    par_dre: list[LigneDre]
    par_semaine: list[LigneSemaine]


class ExportCandidats(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filtres: FiltresCandidats = Field(default_factory=FiltresCandidats)
    finalite: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=300)]
