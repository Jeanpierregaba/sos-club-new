"""Contenus retirés du site (spec 074) : l'équipe les modifie, les republie ou les renvoie pour correction.

- **Brouillon de l'équipe** (articles et actualités) : une version de travail marquée `par_equipe`, copiée de la
  version retirée du site (texte et photos). Elle n'occupe pas `contenu.version_travail_id`, la place de l'auteur : rien
  n'est en ligne et l'auteur n'en voit rien. Si l'auteur reprend son contenu, ce brouillon est abandonné.
- **Republier** : le brouillon, sinon la version retirée, repart en ligne par `decisions.mettre_en_ligne` : même
  adresse, même date de première publication, aucun point, l'auteur prévenu.
- **Renvoyer pour correction** : le contenu passe « à corriger » avec un motif, sur la version de l'auteur en cours,
  sinon le brouillon, sinon la version retirée ; l'auteur la reprend et la soumet de nouveau.

Chaque action passe par `decisions.a_decider` : droits du type, DRE, jamais son propre contenu, verrou de version.
"""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.dependances import Acces
from app.admin.journal import journaliser
from app.articles.schemas import ChampsArticle
from app.articles.service import verifier_axe
from app.comptes.inscription import Refus
from app.moderation import decisions
from app.moderation import service as moteur
from app.moderation.models import Contenu, EtatContenu, EtatVersion, TypeDecision, VersionContenu
from app.moderation.types import type_de

TYPES_MODIFIABLES = decisions.TYPES_MODIFIABLES_RETIRES
MESSAGE_AUTEUR = (
    "L'auteur retravaille ce contenu : renvoie-le pour correction, ou attends qu'il le soumette de nouveau."
)


async def _retire(db: AsyncSession, acces: Acces, contenu_id: UUID, version: int) -> Contenu:
    contenu = await decisions.a_decider(db, acces, contenu_id, version)
    if contenu.etat is not EtatContenu.depublie:
        raise Refus("Ce contenu n'est plus retiré du site : recharge la page.", 409)
    return contenu


def _sans_version_auteur(contenu: Contenu) -> None:
    # Retiré pendant que l'auteur préparait une nouvelle version : sa version garde sa place.
    if contenu.version_travail_id is not None:
        raise Refus(MESSAGE_AUTEUR, 409)


async def _copie(db: AsyncSession, contenu: Contenu, *, par_equipe: bool) -> VersionContenu:
    """Une nouvelle version, copiée de la version retirée du site (texte et photos), hors de la place de l'auteur.
    Jamais d'une révision refusée depuis, même plus récente."""
    retiree = await moteur.version_retiree(db, contenu)
    copie = await moteur.nouvelle_version(db, contenu, dict(retiree.donnees), depuis=retiree)
    contenu.version_travail_id = None
    copie.par_equipe = par_equipe
    return copie


async def ouvrir_brouillon(db: AsyncSession, contenu: Contenu) -> VersionContenu:
    """Le brouillon de l'équipe, ouvert au besoin. À appeler sur un contenu retiré, verrouillé, version contrôlée."""
    if contenu.type not in TYPES_MODIFIABLES:
        raise Refus("Ce contenu ne se modifie pas ici : republie-le ou renvoie-le pour correction.", 409)
    _sans_version_auteur(contenu)
    return await moteur.brouillon_de(db, contenu) or await _copie(db, contenu, par_equipe=True)


def _journal(db: AsyncSession, acces: Acces, contenu: Contenu, action: str, ip: str, **details: Any) -> None:
    journaliser(
        db, f"{contenu.type}_{action}", acces.utilisateur, cible_type="contenu", cible_id=contenu.id,
        perimetre=contenu.dre_code or "national", details=details, adresse_ip=ip,
    )  # fmt: skip


async def modifier(
    db: AsyncSession, acces: Acces, contenu_id: UUID, version: int, champs: ChampsArticle, ip: str
) -> None:
    contenu = await _retire(db, acces, contenu_id, version)
    brouillon = await ouvrir_brouillon(db, contenu)
    await verifier_axe(db, champs.axe_code, brouillon.donnees.get("axe_code"))
    brouillon.donnees = champs.model_dump()
    # Un second modérateur sur l'ancienne version est refusé ; l'auteur ne voit aucune date bouger.
    moteur.avancer_sans_dater(contenu)
    _journal(db, acces, contenu, "modifie_par_equipe", ip, version=brouillon.numero)
    await db.commit()


async def abandonner(db: AsyncSession, acces: Acces, contenu_id: UUID, version: int, ip: str) -> None:
    contenu = await _retire(db, acces, contenu_id, version)
    brouillon = await moteur.brouillon_de(db, contenu)
    if brouillon is None:
        raise Refus("Il n'y a pas de modifications de l'équipe à abandonner.", 409)
    brouillon.etat = EtatVersion.retiree
    moteur.avancer_sans_dater(contenu)
    _journal(db, acces, contenu, "brouillon_abandonne", ip, version=brouillon.numero)
    await db.commit()


async def republier(db: AsyncSession, acces: Acces, contenu_id: UUID, version: int, ip: str) -> None:
    contenu = await _retire(db, acces, contenu_id, version)
    if not type_de(contenu.type).republication:
        raise Refus("Un partage retiré ne se remet pas en ligne : son auteur en déclare un nouveau.", 409)
    _sans_version_auteur(contenu)
    brouillon = await moteur.brouillon_de(db, contenu)
    # Marquée `par_equipe` : l'historique y lit une republication, pas une approbation de l'auteur.
    source = brouillon or await _copie(db, contenu, par_equipe=True)
    # La version passe par l'état « soumise », comme une version approuvée dans la file.
    source.etat = EtatVersion.soumise
    source.soumise_le = datetime.now(UTC)
    contenu.version_travail_id = source.id
    # Un article de l'équipe (spec 061) appartient à l'équipe : personne n'est prévenu, comme à sa publication.
    await decisions.mettre_en_ligne(
        db, acces, contenu, ip, avis=not type_de(contenu.type).collectif, republication=True,
        modifie_par_equipe=brouillon is not None,
    )  # fmt: skip
    await db.commit()


async def renvoyer(db: AsyncSession, acces: Acces, contenu_id: UUID, version: int, motif: str, ip: str) -> None:
    contenu = await _retire(db, acces, contenu_id, version)
    type_contenu = type_de(contenu.type)
    if not type_contenu.correction:
        raise Refus("Ce contenu ne se corrige pas : republie-le ou laisse-le retiré.", 409)
    decisions.motif_suffisant(contenu, motif)
    cible = await moteur.version(db, contenu.version_travail_id)
    if cible is None:
        cible = await moteur.brouillon_de(db, contenu) or await _copie(db, contenu, par_equipe=False)
    # L'auteur part de cette version : `ouvrir_travail` en copie une nouvelle, à sa place.
    cible.etat = EtatVersion.a_corriger
    contenu.version_travail_id = cible.id
    contenu.etat = EtatContenu.a_corriger
    titre = type_contenu.titre(cible.donnees)
    await decisions.consigner(
        db, acces.utilisateur, contenu, cible, TypeDecision.corriger, motif, ip, f"« {titre} » est à corriger",
        "a_corriger",
    )  # fmt: skip
    await db.commit()
