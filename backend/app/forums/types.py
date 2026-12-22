"""Le forum public et son message, déclarés au moteur de modération (ADR-0009, spec 058)."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.clubs import activation
from app.clubs.models import Club
from app.comptes.inscription import Refus
from app.comptes.models import Role, Utilisateur
from app.forums import acces, service
from app.forums.messages_prives import toucher
from app.forums.models import EtatForum, EtatSignalement, Forum, ForumSignalement
from app.forums.schemas import ChampsForum, ChampsMessage
from app.forums.vues import MESSAGE_FORUM
from app.moderation.models import Contenu, VersionContenu
from app.moderation.types import TypeContenu, enregistrer
from app.notifications.service import notifier
from app.points.models import MouvementPoints

if TYPE_CHECKING:
    from app.admin.dependances import Acces

ACTION = "encadreur.sujet_forum"
RECOMPENSES_PAR_MOIS = 2
LONGUEUR_EXTRAIT = 60


async def _points_permis(db: AsyncSession, contenu: Contenu) -> bool:
    """Deux forums récompensés par mois et par encadrant. Appelée sous le verrou de l'auteur : deux approbations
    simultanées ne dépassent pas le plafond."""
    debut = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    recompenses = await db.scalar(
        select(func.count()).where(
            MouvementPoints.utilisateur_id == contenu.auteur_id,
            MouvementPoints.action == ACTION,
            MouvementPoints.montant > 0,
            MouvementPoints.cree_le >= debut,
        )
    )
    return (recompenses or 0) < RECOMPENSES_PAR_MOIS


async def _forum_de(db: AsyncSession, contenu_id: UUID | None) -> Forum | None:
    # Sous verrou : une clôture en cours attend, ou passe avant.
    return await db.scalar(
        select(Forum)
        .where(Forum.contenu_id == contenu_id)
        .with_for_update(key_share=True)
        .execution_options(populate_existing=True)
    )


async def _approuver_forum(db: AsyncSession, contenu: Contenu, donnees: dict[str, Any], premiere: bool) -> None:
    club = await db.get(Club, contenu.club_id)
    if club is None or not activation.est_en_service(club):
        raise Refus("Le club de ce forum n'est plus en service : demande une correction ou refuse-le.", 409)
    auteur = await db.get(Utilisateur, contenu.auteur_id)
    if auteur is None or not await acces.est_encadreur_du_club(db, auteur, club.id):
        raise Refus("L'encadrant n'est plus rattaché à ce club : refuse ce forum.", 409)


async def _annoncer_forum(db: AsyncSession, contenu: Contenu) -> None:
    forum = await _forum_de(db, contenu.id)
    if forum is None:
        return
    version = await db.get(VersionContenu, contenu.version_publiee_id) if contenu.version_publiee_id else None
    titre = str(version.donnees.get("titre", "")) if version else ""
    for destinataire in await service.du_club(db, forum.club_id, sauf=contenu.auteur_id):
        notifier(
            db, destinataire, "forum_ouvert", f"Nouveau forum public de ton club : {titre}"[:200],
            "Chaque message est relu par l'équipe avant de paraître.", service.lien_public(forum.id),
        )  # fmt: skip


FORUM = enregistrer(
    TypeContenu(
        code=service.TYPE,
        libelle="forum",
        schema=ChampsForum,
        actions_auteur={Role.encadreur: ACTION},
        titre=lambda donnees: str(donnees.get("titre") or "Forum sans titre"),
        lien_auteur=lambda _contenu_id: "/mes-forums",
        adresse=False,
        avis_approbation="est ouvert au public",
        motif_min=10,
        points_permis=_points_permis,
        a_chaque_approbation=_approuver_forum,
        a_la_publication=_annoncer_forum,
    )
)


def _extrait(texte: str) -> str:
    ligne = " ".join(texte.split())
    return ligne if len(ligne) <= LONGUEUR_EXTRAIT else f"{ligne[: LONGUEUR_EXTRAIT - 1].rstrip()}…"


async def _approuver_message(db: AsyncSession, contenu: Contenu, donnees: dict[str, Any], premiere: bool) -> None:
    forum = await _forum_de(db, contenu.parent_id)
    parent = await db.get(Contenu, contenu.parent_id) if contenu.parent_id else None
    if forum is None or forum.etat is not EtatForum.ouvert or parent is None or parent.version_publiee_id is None:
        raise Refus("Le forum de ce message est clos ou retiré : refuse ce message, il ne peut plus paraître.", 409)
    # Exclu, restreint, ancien élève, club à l'arrêt : ce qu'il ne pourrait plus écrire ne paraît pas non plus.
    if await acces.raison(db, await db.get(Utilisateur, contenu.auteur_id), forum) is not None:
        raise Refus("Son auteur n'a plus le droit d'écrire dans ce forum : refuse ce message.", 409)


async def _annoncer_message(db: AsyncSession, contenu: Contenu) -> None:
    forum = await _forum_de(db, contenu.parent_id)
    version = await db.get(VersionContenu, contenu.version_publiee_id) if contenu.version_publiee_id else None
    if forum is None or version is None:
        return
    await toucher(db, forum.id, datetime.now(UTC))
    cible = version.donnees.get("reponse_a")
    origine = await db.get(Contenu, UUID(cible)) if cible else None
    if origine is not None and origine.auteur_id != contenu.auteur_id and origine.version_publiee_id is not None:
        notifier(
            db, origine.auteur_id, "forum_reponse", "Réponse à ton message dans un forum public", None,
            service.lien_public(forum.id),
        )  # fmt: skip


async def _retirer_message(db: AsyncSession, contenu: Contenu, _par: Acces | None) -> None:
    """Retiré du site par l'équipe : ses signalements sont confirmés."""
    await db.execute(
        update(ForumSignalement)
        .where(ForumSignalement.contenu_id == contenu.id, ForumSignalement.etat == EtatSignalement.en_attente)
        .values(etat=EtatSignalement.confirme, decide_le=datetime.now(UTC))
    )


MESSAGE = enregistrer(
    TypeContenu(
        code=MESSAGE_FORUM,
        libelle="message",
        schema=ChampsMessage,
        # Un message ne rapporte rien (décision du 2026-12-01).
        actions_auteur={},
        titre=lambda donnees: _extrait(str(donnees["texte"])),
        lien_auteur=lambda _contenu_id: "/forums",
        adresse=False,
        correction=False,
        a_chaque_approbation=_approuver_message,
        a_la_publication=_annoncer_message,
        au_retrait=_retirer_message,
    )
)
