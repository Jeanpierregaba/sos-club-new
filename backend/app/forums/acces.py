"""Qui lit, qui écrit, qui anime un forum (spec 058). Toutes les routes passent par ce module.

Un forum privé n'existe que pour les membres et les encadrants de son club : pour tout autre, `Introuvable` (404), jamais
un refus qui en révélerait l'existence. L'équipe passe par ses propres routes (`administration`).
"""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import exists, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.clubs import activation
from app.clubs.models import Adhesion, Club, EtatAdhesion, Rattachement
from app.clubs.requetes import encadreurs_actifs
from app.comptes.models import Role, StatutCompte, Utilisateur
from app.eleves import statut
from app.encadreurs.models import Encadreur, EtatVerification
from app.forums.models import EtatForum, Forum, ForumExclusion, VisibiliteForum
from app.moderation.models import Contenu
from app.moderation.service import Introuvable

# Assez fort pour que deux envois au même instant se suivent : avec un verrou partagé, chacun attendrait l'autre pour
# dater le dernier message.
VERROU = {"key_share": True}

CLOS = "Ce forum est clos : il se lit encore, sans nouveau message."
CLUB_EN_PAUSE = "Le club de ce forum n'est plus actif, ou n'a plus d'encadrant : le forum est en lecture seule."
EXCLU = "Un encadrant ou l'équipe t'a retiré le droit d'écrire dans ce forum. Tu peux encore le lire."
RESTREINT = "Ton compte est restreint : complète ta fiche d'adhésion dans ton espace pour écrire."
NON_MEMBRE = "Seuls les élèves confirmés dans un club et les encadrants vérifiés écrivent dans les forums."


@dataclass(frozen=True)
class Droits:
    animer: bool
    raison: str | None

    @property
    def ecrire(self) -> bool:
        return self.raison is None

    @property
    def signaler(self) -> bool:
        """Qui peut écrire peut signaler, même dans un forum clos ou en pause ; pas un élève exclu ou restreint."""
        return self.raison in (None, CLOS, CLUB_EN_PAUSE)


async def est_encadreur_du_club(db: AsyncSession, utilisateur: Utilisateur, club_id: UUID) -> bool:
    if utilisateur.role is not Role.encadreur:
        return False
    return bool(await db.scalar(encadreurs_actifs(club_id).where(Rattachement.encadreur_id == utilisateur.id)))


async def est_membre_du_club(db: AsyncSession, utilisateur: Utilisateur, club_id: UUID) -> bool:
    """Élève confirmé, compte actif. Un président est membre de droit. Un ancien élève (spec 034) ne l'est plus : son
    adhésion reste active en base, mais il est adulte ou parti."""
    if utilisateur.role is not Role.eleve or utilisateur.statut is not StatutCompte.actif:
        return False
    if utilisateur.ancien_eleve_le is not None:
        return False
    return bool(
        await db.scalar(
            select(
                exists().where(
                    Adhesion.club_id == club_id,
                    Adhesion.eleve_id == utilisateur.id,
                    Adhesion.etat == EtatAdhesion.active,
                )
                | exists().where(Club.id == club_id, Club.president_id == utilisateur.id)
            )
        )
    )


async def est_du_club(db: AsyncSession, utilisateur_id: UUID | None, club_id: UUID) -> bool:
    """Membre ou encadrant aujourd'hui : rien d'un forum privé, pas même une notification, ne part ailleurs."""
    utilisateur = await db.get(Utilisateur, utilisateur_id) if utilisateur_id else None
    if utilisateur is None:
        return False
    return await est_encadreur_du_club(db, utilisateur, club_id) or await est_membre_du_club(db, utilisateur, club_id)


async def club_anime(db: AsyncSession, club_id: UUID) -> bool:
    """Le club est en service et garde au moins un encadrant actif : sans eux, ses forums sont en lecture seule."""
    club = await db.get(Club, club_id)
    if club is None or not activation.est_en_service(club):
        return False
    return bool(await db.scalar(encadreurs_actifs(club_id).limit(1)))


async def est_exclu(db: AsyncSession, forum_id: UUID, utilisateur_id: UUID) -> bool:
    return bool(
        await db.scalar(
            select(
                exists().where(
                    ForumExclusion.forum_id == forum_id,
                    ForumExclusion.eleve_id == utilisateur_id,
                    ForumExclusion.levee_le.is_(None),
                )
            )
        )
    )


async def en_ligne(db: AsyncSession, forum: Forum) -> bool:
    """Un forum public approuvé, et que l'équipe n'a pas retiré."""
    if forum.visibilite is not VisibiliteForum.public or forum.etat is EtatForum.retire:
        return False
    contenu = await db.get(Contenu, forum.contenu_id) if forum.contenu_id else None
    return contenu is not None and contenu.version_publiee_id is not None


async def raison(db: AsyncSession, utilisateur: Utilisateur | None, forum: Forum) -> str | None:
    """Pourquoi cette personne, qui lit le forum, ne peut pas y écrire ; None si elle le peut."""
    if utilisateur is None:
        return "Connecte-toi pour écrire dans ce forum."
    if utilisateur.role is Role.eleve:
        droits = await statut.droits(db, utilisateur)
        # Un ancien élève n'est plus membre d'un club (spec 034).
        if utilisateur.ancien_eleve_le is not None or utilisateur.statut is not StatutCompte.actif:
            return NON_MEMBRE
        if droits.restreint:
            return RESTREINT
        if not droits.membre:
            return NON_MEMBRE
        if await est_exclu(db, forum.id, utilisateur.id):
            return EXCLU
    elif utilisateur.role is Role.encadreur:
        encadreur = await db.get(Encadreur, utilisateur.id)
        actif = utilisateur.statut is StatutCompte.actif
        if not actif or encadreur is None or encadreur.etat is not EtatVerification.actif:
            return NON_MEMBRE
    else:
        return NON_MEMBRE
    if forum.etat is not EtatForum.ouvert:
        return CLOS
    if not await club_anime(db, forum.club_id):
        return CLUB_EN_PAUSE
    return None


async def forum_prive(
    db: AsyncSession, utilisateur: Utilisateur, forum_id: UUID, *, verrouiller: bool = False
) -> tuple[Forum, Droits]:
    """Un forum privé que cette personne peut lire, avec ses droits ; sinon `Introuvable`."""
    forum = await db.get(
        Forum, forum_id, with_for_update=VERROU if verrouiller else None, populate_existing=verrouiller
    )
    if forum is None or forum.visibilite is not VisibiliteForum.prive or forum.etat is EtatForum.retire:
        raise Introuvable
    animer = await est_encadreur_du_club(db, utilisateur, forum.club_id)
    if not animer and not await est_membre_du_club(db, utilisateur, forum.club_id):
        raise Introuvable
    return forum, Droits(animer=animer, raison=await raison(db, utilisateur, forum))


async def forum_public(db: AsyncSession, utilisateur: Utilisateur | None, forum_id: UUID) -> tuple[Forum, Droits]:
    """Un forum public en ligne, avec les droits de cette personne (ou d'un visiteur)."""
    forum = await db.get(Forum, forum_id)
    if forum is None or not await en_ligne(db, forum):
        raise Introuvable
    animer = utilisateur is not None and await est_encadreur_du_club(db, utilisateur, forum.club_id)
    return forum, Droits(animer=animer, raison=await raison(db, utilisateur, forum))


async def forum_anime(
    db: AsyncSession, utilisateur: Utilisateur, forum_id: UUID, *, verrouiller: bool = False
) -> Forum:
    """Un forum, privé ou public, du club dont cette personne est un encadrant actif ; sinon `Introuvable`."""
    forum = await db.get(Forum, forum_id, with_for_update=verrouiller or None, populate_existing=verrouiller)
    if forum is None or forum.etat is EtatForum.retire:
        raise Introuvable
    if not await est_encadreur_du_club(db, utilisateur, forum.club_id):
        raise Introuvable
    return forum


async def verrouiller_auteur(db: AsyncSession, utilisateur: Utilisateur) -> None:
    """Les envois et signalements d'une même personne se suivent : plafonds et doublons se comptent sans course. Plus
    faible que le verrou du moteur : deux personnes qui se répondent au même instant ne se bloquent pas."""
    await db.execute(select(Utilisateur.id).where(Utilisateur.id == utilisateur.id).with_for_update(**VERROU))
