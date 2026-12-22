"""Registre des types de contenu modérés (ADR-0009). Chaque type déclare le schéma de ses champs, l'action du
barème de son auteur selon son rôle, et ce que la file et les notifications en montrent. Le moteur ne connaît
rien d'autre d'un type."""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.comptes.models import Role
from app.moderation.models import Contenu

if TYPE_CHECKING:
    from app.admin.dependances import Acces


@dataclass(frozen=True)
class TypeContenu:
    code: str
    # « l'article », pour les messages : « Ton article a été publié ».
    libelle: str
    schema: type[BaseModel]
    # Action du barème créditée à l'auteur à la première approbation, selon son rôle ; absente = aucun point.
    actions_auteur: dict[Role, str]
    # Le titre montré dans la file et dans les notifications.
    titre: Callable[[dict[str, Any]], str]
    # Chemin du site où l'auteur retrouve son contenu.
    lien_auteur: Callable[[UUID], str]
    # Une adresse publique à la première approbation (un article) ; un commentaire se lit sous son article.
    adresse: bool = True
    # La décision « à corriger » : un commentaire est court, son auteur en écrit un autre.
    correction: bool = True
    # La décision « retirer du site » : une proposition de fiche (spec 026) s'applique, elle ne se dépublie pas.
    depublication: bool = True
    # Pour les notifications : « Ton article … est publié », « Ta actualité » → « Ta … publiée ».
    determinant: str = "Ton"
    accord: str = ""
    # Appelée à la première approbation, sous le verrou de l'auteur : faux = publié sans points (plafond du jour).
    points_permis: Callable[[AsyncSession, Contenu], Awaitable[bool]] | None = None
    # Appelée à la première approbation, dans la transaction de la décision (notifier l'auteur de l'article…).
    a_la_publication: Callable[[AsyncSession, Contenu], Awaitable[None]] | None = None
    # Spec 038 (rapports) ------------------------------------------------------------------------------------------
    # La fin de la notification d'approbation : « est approuvé » plutôt que « est publié » pour un contenu privé.
    avis_approbation: str | None = None
    # Remplace le crédit par défaut (`actions_auteur`, clé `<type>:<contenu>`) à la première approbation : reçoit le
    # modérateur (absent pour un type publié d'office), pour des clés et des bénéficiaires propres au type (club, mois,
    # semestre).
    crediter: Callable[[AsyncSession, Contenu, UUID | None], Awaitable[None]] | None = None
    # L'approbation « comme doublon » d'un autre contenu : vérifie et enregistre le lien, avant le crédit.
    lier_doublon: Callable[[AsyncSession, Contenu, UUID], Awaitable[None]] | None = None
    # Les autres destinataires des notifications de soumission et de décision (encadreurs du club…).
    destinataires: Callable[[AsyncSession, Contenu], Awaitable[list[UUID]]] | None = None
    # Le complément d'aperçu propre au type, à partir de la version soumise (un rapport : référence, documents…).
    complement_apercu: Callable[[AsyncSession, Contenu, UUID], Awaitable[Any]] | None = None
    # La longueur minimale du motif d'une correction ou d'un refus (10 pour un rapport, spec 038).
    motif_min: int = 1
    # Le nombre de contenus de ce type qu'un auteur peut avoir en attente de modération.
    max_en_attente: int = 3
    # Spec 041 (agenda) -------------------------------------------------------------------------------------------
    # Un domaine de droits propre au type : décider exige aussi « <domaine> : approuver », retirer du site
    # « <domaine> : dépublier », en plus des droits de la modération.
    domaine_droit: str | None = None
    # Appelée à chaque approbation (première ou révision), dans la transaction de la décision, avec les champs validés
    # de la version approuvée : un événement de l'agenda y recopie sa version publique.
    a_chaque_approbation: Callable[[AsyncSession, Contenu, dict[str, Any], bool], Awaitable[None]] | None = None
    # Appelée quand le contenu est retiré du site, dans la transaction de la décision, avec les droits du
    # collaborateur qui le retire (aucun quand l'auteur retire le sien).
    au_retrait: Callable[[AsyncSession, Contenu, Acces | None], Awaitable[None]] | None = None
    # Spec 061 (articles de l'équipe) -----------------------------------------------------------------------------
    # Le contenu appartient à l'équipe, pas à son créateur : tout collaborateur qui a le droit du domaine le modifie,
    # et le compte du créateur (désactivé depuis) ne bloque pas sa publication.
    collectif: bool = False
    # Spec 062 (commentaires) et 078 (partages) --------------------------------------------------------------------
    # Publié dès l'envoi, sans file de modération (ADR-0018, ADR-0023) : le plafond d'attente ne s'applique pas, rien
    # n'est à compter dans « À modérer », et l'équipe retire après coup.
    publication_d_office: bool = False
    # Le droit « <domaine> : approuver » suffit pour retirer un contenu de ce domaine, qui n'a pas de « dépublier ».
    retrait_par_approbation: bool = False
    # Un contenu retiré du site se remet en ligne (spec 074) ; pas un partage, dont les points sont annulés.
    republication: bool = True
    # La fin de la notification d'un retrait : « « … » a été retiré du site ».
    avis_retrait: str = "a été retiré du site"


TYPES: dict[str, TypeContenu] = {}


def enregistrer(type_contenu: TypeContenu) -> TypeContenu:
    TYPES[type_contenu.code] = type_contenu
    return type_contenu


def type_de(code: str) -> TypeContenu:
    return TYPES[code]


def types_d_office() -> list[str]:
    """Les types publiés dès l'envoi : ils n'attendent personne, donc ne se comptent pas comme contenus à modérer."""
    return [code for code, type_contenu in TYPES.items() if type_contenu.publication_d_office]
