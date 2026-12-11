"""Photos des articles gérées par l'équipe (spec 067, ADR-0019).

Un collaborateur qui peut approuver un article (ou une actualité de club) en ajoute, remplace ou retire les photos :

- article en attente : la version soumise change sur place, avant la décision ;
- article en ligne : une nouvelle version, copiée de la version en ligne, reçoit le changement et devient aussitôt la
  version en ligne, sans points ni changement d'adresse ou de date ;
- article retiré du site : le brouillon de l'équipe change, sans rien publier ni prévenir l'auteur (spec 074) ;
- pendant que l'auteur retravaille son article, ou après un refus, rien ne change.

L'auteur est prévenu, une seule fois tant qu'il n'a pas lu la notification, et chaque action est journalisée.
"""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.dependances import Acces
from app.articles.schemas import PhotoModification
from app.comptes.inscription import Refus
from app.moderation import decisions, photos, retires
from app.moderation import service as moteur
from app.moderation.models import Contenu, EtatContenu, EtatVersion, VersionContenu
from app.moderation.service import Introuvable
from app.moderation.types import type_de
from app.notifications.models import Notification
from app.notifications.service import notifier

DETAILS = {"par_equipe": True}


async def _cible(db: AsyncSession, acces: Acces, contenu_id: UUID, version: int) -> tuple[Contenu, VersionContenu]:
    """Le contenu verrouillé et la version à changer. Pour un article en ligne, la version est une nouvelle révision,
    publiée par `_finir` dans la même transaction."""
    existant = await db.get(Contenu, contenu_id)
    if existant is None or existant.type not in decisions.TYPES_PHOTOS_EQUIPE:
        raise Introuvable
    contenu = await decisions.a_decider(db, acces, contenu_id, version)
    if contenu.etat in {EtatContenu.brouillon, EtatContenu.a_corriger}:
        raise Refus("L'auteur est en train de modifier cet article : attends qu'il le renvoie.", 409)
    if not decisions.etat_photos_modifiable(contenu):
        raise Refus("Les photos de cet article ne peuvent plus être modifiées.", 409)
    if contenu.etat is EtatContenu.en_attente:
        soumise = await moteur.version(db, contenu.version_travail_id)
        assert soumise is not None and soumise.etat is EtatVersion.soumise
        return contenu, soumise
    if contenu.etat is EtatContenu.depublie:
        # Retiré du site : le brouillon de l'équipe (spec 074), qui ne part en ligne qu'à la republication.
        return contenu, await retires.ouvrir_brouillon(db, contenu)
    # Reprend le texte et les photos de la version en ligne (et devient la version de travail le temps du changement).
    return contenu, await moteur.ouvrir_revision(db, contenu)


def _finir(db: AsyncSession, contenu: Contenu, cible: VersionContenu) -> photos.Finir:
    async def finir() -> None:
        if contenu.etat is EtatContenu.publie:
            cible.etat = EtatVersion.approuvee
            contenu.version_publiee_id = cible.id
            contenu.version_travail_id = None
        # Toucher le contenu fait avancer sa version : un second changement fait sur l'ancienne est refusé. Sur un
        # brouillon de l'équipe (spec 074), la date que voit l'auteur ne bouge pas.
        if contenu.etat is EtatContenu.depublie:
            moteur.avancer_sans_dater(contenu)
        else:
            contenu.modifie_le = datetime.now(UTC)
        # Un brouillon de l'équipe n'est pas en ligne : l'auteur n'est prévenu qu'à la republication.
        if contenu.etat is not EtatContenu.depublie:
            await _prevenir(db, contenu, cible)

    return finir


async def _prevenir(db: AsyncSession, contenu: Contenu, cible: VersionContenu) -> None:
    type_contenu = type_de(contenu.type)
    titre_contenu = type_contenu.titre(cible.donnees)
    titre = (
        f"L'équipe des Clubs Santé a modifié les photos de l'actualité « {titre_contenu} » de ton club."
        if contenu.type == "actualite"
        else f"L'équipe des Clubs Santé a modifié les photos de ton article « {titre_contenu} »."
    )
    lien = type_contenu.lien_auteur(contenu.id)
    destinataires = [contenu.auteur_id]
    if type_contenu.destinataires is not None:
        destinataires += [d for d in await type_contenu.destinataires(db, contenu) if d != contenu.auteur_id]
    genre = f"{contenu.type}_photos_equipe"
    for destinataire in destinataires:
        # Une série de changements ne fait qu'une notification tant qu'elle n'est pas lue.
        deja = await db.scalar(
            select(
                exists().where(
                    Notification.utilisateur_id == destinataire,
                    Notification.type == genre,
                    Notification.titre == titre[:200],
                    Notification.lue_le.is_(None),
                )
            )
        )
        if not deja:
            notifier(db, destinataire, genre, titre[:200], None, lien)


async def ajouter(
    db: AsyncSession,
    acces: Acces,
    contenu_id: UUID,
    version: int,
    octets: bytes,
    legende: str | None,
    couverture: bool,
    ip: str,
) -> None:
    # L'image d'abord, sans verrou ni transaction : le traitement est long, et un refus ne touche à rien.
    preparees = await photos.preparer(octets)
    contenu, cible = await _cible(db, acces, contenu_id, version)
    await photos.ajouter(
        db, contenu, acces.utilisateur, preparees, legende, couverture, ip,
        version=cible, details=DETAILS, finir=_finir(db, contenu, cible),
    )  # fmt: skip


async def remplacer(
    db: AsyncSession,
    acces: Acces,
    contenu_id: UUID,
    photo_id: UUID,
    version: int,
    octets: bytes,
    legende: str | None,
    ip: str,
) -> None:
    preparees = await photos.preparer(octets)
    contenu, cible = await _cible(db, acces, contenu_id, version)
    await photos.remplacer(
        db, contenu, cible, acces.utilisateur, photo_id, preparees, legende, ip,
        details=DETAILS, finir=_finir(db, contenu, cible),
    )  # fmt: skip


async def modifier(
    db: AsyncSession, acces: Acces, contenu_id: UUID, photo_id: UUID, entree: PhotoModification, ip: str
) -> None:
    if not entree.model_fields_set - {"version"}:
        # Sur un article en ligne, un changement vide publierait une révision identique et préviendrait l'auteur.
        raise Refus("Indique ce qui change : la légende, la couverture ou l'ordre.", 422)
    contenu, cible = await _cible(db, acces, contenu_id, entree.version)
    options: dict[str, Any] = {
        "legende": entree.legende or None,
        "changer_legende": "legende" in entree.model_fields_set,
        "couverture": entree.couverture,
        "ordre": entree.ordre,
    }
    await photos.modifier(
        db, contenu, photo_id, **options, version=cible, journal=(acces.utilisateur, ip, DETAILS),
        finir=_finir(db, contenu, cible),
    )  # fmt: skip


async def retirer(db: AsyncSession, acces: Acces, contenu_id: UUID, photo_id: UUID, version: int, ip: str) -> None:
    contenu, cible = await _cible(db, acces, contenu_id, version)
    await photos.retirer(
        db, contenu, acces.utilisateur, photo_id, ip, version=cible, details=DETAILS, finir=_finir(db, contenu, cible)
    )
