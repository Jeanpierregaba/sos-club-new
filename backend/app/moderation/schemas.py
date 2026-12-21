from datetime import datetime
from typing import Annotated, Any
from uuid import UUID

from pydantic import BaseModel, StringConstraints

from app.articles.schemas import ChampsArticle
from app.moderation.models import EtatContenu, TypeDecision

Motif = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class ApprobationEntree(BaseModel):
    version: int
    # Spec 038 : approuver un rapport comme doublon d'un rapport approuvé du même club (aucun point).
    doublon_de: UUID | None = None


class DecisionModerationEntree(BaseModel):
    """Correction, refus ou dépublication : le motif est obligatoire, et l'auteur le lit."""

    version: int
    motif: Motif


class VersionLue(BaseModel):
    """Republier un contenu retiré (spec 074) : la version que le modérateur a lue."""

    version: int


class BrouillonEquipeEntree(ChampsArticle):
    """Le brouillon de l'équipe sur un article ou une actualité retirés (spec 074)."""

    version: int


class AuteurFile(BaseModel):
    """Le modérateur voit qui écrit (nom complet, établissement) : la file est réservée à l'espace admin."""

    id: UUID
    nom: str
    identifiant: str
    profil: str
    etablissement: str | None
    dre_code: str | None


class ParentContenu(BaseModel):
    """L'article d'un commentaire (spec 025) : le modérateur juge le commentaire dans son contexte."""

    adresse: str | None
    titre: str


class ClubContenu(BaseModel):
    """Le club au nom duquel le président écrit (spec 026)."""

    id: UUID
    nom: str


class FicheActuelle(BaseModel):
    """La fiche publique du club au moment de la lecture : l'« avant » d'une proposition de fiche."""

    description: str | None
    axes: list[str]


class ElementFile(BaseModel):
    id: UUID
    type: str
    parent: ParentContenu | None = None
    club: ClubContenu | None = None
    depublication_possible: bool = True
    # Faux pour un type sans décision « à corriger » (un commentaire).
    correction_possible: bool = True
    # Faux si le type a son propre domaine de droits (l'agenda) et que le collaborateur ne l'a pas : lecture seule.
    decision_possible: bool = True
    titre: str
    etat: EtatContenu
    axe_code: str | None
    auteur: AuteurFile
    # Vrai pour une nouvelle version d'un contenu déjà en ligne.
    nouvelle_version: bool
    en_ligne: bool
    adresse: str | None
    soumis_le: datetime | None
    modifie_le: datetime
    version: int


class FileModeration(BaseModel):
    total: int
    page: int
    par_page: int
    contenus: list[ElementFile]


class DecisionPassee(BaseModel):
    decision: TypeDecision
    motif: str | None
    decide_par: str | None
    decide_le: datetime
    # Spec 074 : l'approbation qui remet en ligne un contenu retiré du site.
    republication: bool = False


class PhotoModeration(BaseModel):
    id: UUID
    legende: str | None
    couverture: bool
    ordre: int
    largeur: int
    hauteur: int
    attestation: str
    attestee_le: datetime
    effacee: bool
    # Ajoutée (et attestée) par un collaborateur, pas par l'auteur (spec 067) : celui qui approuve le sait.
    par_equipe: bool


class ApercuModeration(ElementFile):
    # Les champs de la version soumise (ou de travail), et ceux de la version en ligne : l'admin compare.
    soumise: dict[str, Any] | None
    publiee: dict[str, Any] | None
    photos_soumises: list[PhotoModeration]
    photos_publiees: list[PhotoModeration]
    decisions: list[DecisionPassee]
    fiche_actuelle: FicheActuelle | None = None
    # Spec 038 : ce qui est propre à un rapport (référence, période, documents, doublons, points prévus).
    rapport: RapportModeration | None = None
    # Spec 067 : le collaborateur peut ajouter, remplacer ou retirer les photos (article ou actualité, en attente ou
    # en ligne sans version de travail de l'auteur).
    photos_modifiables: bool = False
    # Spec 074 : un contenu retiré du site. `soumise` et `photos_soumises` sont alors celles du brouillon de l'équipe,
    # s'il en a un.
    brouillon_equipe: bool = False
    republication_possible: bool = False
    renvoi_possible: bool = False
    edition_possible: bool = False


# Rapports (spec 038) -------------------------------------------------------------------------------------------


class RapportVoisin(BaseModel):
    id: UUID
    reference: str
    etat: EtatContenu
    titre: str


class DocumentModeration(BaseModel):
    id: UUID
    nom: str
    type: str
    octets: int


class RapportModeration(BaseModel):
    reference: str | None
    modele: str
    periode: str | None
    type_activite: str | None
    doublon_de: RapportVoisin | None
    doublons_probables: list[RapportVoisin]
    documents: list[DocumentModeration]
    # Ce que l'approbation créditerait au barème actuel ; rien pour un président (auteur) ni pour un doublon.
    points_auteur: int | None
    points_club: int | None


ApercuModeration.model_rebuild()
