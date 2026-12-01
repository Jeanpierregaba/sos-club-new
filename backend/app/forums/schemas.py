"""Schémas des forums (spec 058). Aucun de ceux que lisent un élève, un encadreur ou le public ne porte le nom d'un
élève : seulement sa signature."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.articles.schemas import Signature
from app.commentaires.schemas import normaliser
from app.forums.models import EtatForum, EtatMessage, VisibiliteForum
from app.moderation.models import EtatContenu

LONGUEUR_MESSAGE = 1000


def _une_ligne(valeur: str) -> str:
    return " ".join(normaliser(valeur).split())


def _entre(minimum: int, maximum: int, quoi: str) -> AfterValidator:
    def verifier(valeur: str) -> str:
        if not minimum <= len(valeur) <= maximum:
            raise ValueError(f"{quoi} compte de {minimum} à {maximum} caractères.")
        return valeur

    return AfterValidator(verifier)


Titre = Annotated[
    str,
    Field(max_length=480),
    AfterValidator(_une_ligne),
    _entre(5, 120, "Le titre"),
]
Presentation = Annotated[
    str, Field(max_length=8000), AfterValidator(normaliser), _entre(20, 2000, "La présentation"),
]  # fmt: skip
Texte = Annotated[
    str, Field(max_length=4 * LONGUEUR_MESSAGE), AfterValidator(normaliser),
    _entre(1, LONGUEUR_MESSAGE, "Ton message"),
]  # fmt: skip
Motif = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class _Entree(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ChampsForum(_Entree):
    """Le sujet d'un forum : celui d'un public est validé par l'équipe, par le moteur de modération."""

    titre: Titre
    axe_code: str = Field(max_length=40)
    presentation: Presentation


class CreationForum(ChampsForum):
    visibilite: VisibiliteForum


class ModificationForum(ChampsForum):
    version: int = Field(ge=1)


class VersionEntree(_Entree):
    version: int = Field(ge=1)


class MessageEntree(_Entree):
    texte: Texte
    reponse_a: UUID | None = None
    # Dans un forum public, un élève choisit de montrer son club (Q20).
    afficher_club: bool = True


class MotifEntree(_Entree):
    motif: Motif


class MotifAnimation(StrEnum):
    """Les motifs d'un encadreur, en liste fermée : un texte libre, lu du seul élève, serait un message individuel
    d'adulte à mineur, ce que l'ADR-0017 interdit."""

    propos_blessants = "propos_blessants"
    coordonnees = "coordonnees"
    conseil_sante = "conseil_sante"
    hors_sujet = "hors_sujet"
    repetition = "repetition"
    regles = "regles"


LIBELLES_MOTIFS: dict[MotifAnimation, str] = {
    MotifAnimation.propos_blessants: "Propos blessants, moqueurs ou menaçants",
    MotifAnimation.coordonnees: "Informations personnelles ou coordonnées",
    MotifAnimation.conseil_sante: "Diagnostic, traitement ou conseil de santé risqué",
    MotifAnimation.hors_sujet: "Hors du sujet du forum",
    MotifAnimation.repetition: "Messages répétés ou publicité",
    MotifAnimation.regles: "Autre manquement aux règles du forum",
}

# L'état du message que la personne a lu : si un collègue a décidé entre-temps, la décision est refusée (409).
EtatLu = Literal[EtatMessage.visible, EtatMessage.masque]


class RetraitEntree(_Entree):
    motif: MotifAnimation
    etat: EtatLu


class RetraitEquipeEntree(_Entree):
    motif: Motif
    etat: EtatLu


class ExclusionEntree(_Entree):
    """L'élève se désigne par un de ses messages : l'encadreur ne connaît pas son compte."""

    message_id: UUID
    motif: MotifAnimation


class ExclusionEquipeEntree(_Entree):
    message_id: UUID
    motif: Motif


class ChampsMessage(BaseModel):
    """Un message public, dans le moteur de modération."""

    texte: str
    reponse_a: UUID | None = None
    afficher_club: bool = True


# Sorties -------------------------------------------------------------------------------------------------------


class ForumResume(BaseModel):
    id: UUID
    visibilite: VisibiliteForum
    etat: EtatForum
    titre: str
    axe_code: str
    club: str
    anime_par: Signature | None
    messages: int
    participants: int
    cree_le: datetime
    dernier_message_le: datetime | None


class DroitsForum(BaseModel):
    ecrire: bool
    signaler: bool
    animer: bool
    # Pourquoi écrire est impossible, à montrer telle quelle ; vide si on peut écrire.
    raison: str | None


class ForumDetail(ForumResume):
    presentation: str
    droits: DroitsForum


class MessageForum(BaseModel):
    id: UUID
    # Nul pour un message masqué ou retiré : sa place reste, pas son texte.
    texte: str | None
    etat: EtatMessage
    signature: Signature | None
    # « encadreur » : mis en avant dans le fil.
    animateur: bool
    mien: bool
    reponse_a: UUID | None
    cree_le: datetime
    signale: bool
    motif: str | None = None
    # Retiré par son auteur, et non par un animateur ou l'équipe.
    retire_par_auteur: bool = False


class PageMessages(BaseModel):
    messages: list[MessageForum]
    total: int
    page: int
    pages: int


class PageForums(BaseModel):
    forums: list[ForumResume]
    total: int
    page: int
    pages: int


class MessagePublicAuteur(BaseModel):
    """Un message public vu par son auteur, en attente ou refusé."""

    id: UUID
    texte: str
    etat: EtatContenu
    motif: str | None
    cree_le: datetime


class ForumAnime(ForumResume):
    """Un forum du club, vu par un de ses encadreurs : l'état de modération d'un public en plus."""

    etat_contenu: EtatContenu | None
    motif_decision: str | None
    version: int
    presentation: str
    mien: bool
    modifiable: bool
    soumettable: bool
    retirable: bool
    supprimable: bool
    en_ligne: bool
    signalements: int


class MesForums(BaseModel):
    forums: list[ForumAnime]
    club: str
    peut_creer: bool
    raison: str | None


class SignalementAnime(BaseModel):
    id: UUID
    message_id: UUID
    texte: str
    signature: Signature | None
    motifs: list[str]
    nombre: int
    signale_le: datetime
    masque: bool
    # Faux pour un message d'encadreur : l'équipe seule en décide.
    decidable: bool


class ExclusionAnimee(BaseModel):
    id: UUID
    pseudonyme: str
    motif: str
    cree_le: datetime
    # Décidée par l'équipe : elle seule la lève.
    par_equipe: bool


class AnimationForum(BaseModel):
    forum: ForumDetail
    signalements: list[SignalementAnime]
    exclusions: list[ExclusionAnimee]


# Équipe --------------------------------------------------------------------------------------------------------


class ForumAdmin(ForumResume):
    dre_code: str | None
    en_ligne: bool
    signalements: int


class PageForumsAdmin(BaseModel):
    forums: list[ForumAdmin]
    total: int
    page: int
    pages: int
    signalements_en_attente: int


class ForumAdminDetail(ForumAdmin):
    presentation: str
    motif: str | None
    contenu_id: UUID | None
    exclusions: list[ExclusionAnimee]


class MessageAdmin(BaseModel):
    id: UUID
    texte: str
    etat: EtatMessage
    auteur: str
    role: str | None
    utilisateur_id: UUID | None
    cree_le: datetime
    motif: str | None
    signalements: int


class PageMessagesAdmin(BaseModel):
    messages: list[MessageAdmin]
    total: int
    page: int
    pages: int


class SignalementForumAdmin(BaseModel):
    cible: Literal["message", "contenu"]
    cible_id: UUID
    forum_id: UUID
    forum: str
    visibilite: VisibiliteForum
    texte: str
    auteur: str
    role: str | None
    masque: bool
    motifs: list[str]
    nombre: int
    signale_le: datetime
