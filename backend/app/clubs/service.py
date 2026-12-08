"""Le club vu par l'élève et par le public (spec 019, 033). La présidence et le bureau sont dans `bureau.py`.

Le club n'a pas de compte : il est rattaché à l'établissement de son demandeur, qui est un élève. Aucune
ligne de points n'est écrite ici.
"""

import logging
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.articles.public import actualites_du_club
from app.clubs import activation
from app.clubs.models import (
    CLUB_VIVANT,
    Club,
    ClubAxe,
    EtatClub,
)
from app.clubs.schemas import (
    ClubFiche,
    ClubPodium,
    ClubPublic,
    ClubResume,
    MonClub,
)
from app.comptes.inscription import etablissement_rattache
from app.comptes.models import Role, Utilisateur
from app.eleves.models import Eleve
from app.points import service as points
from app.referentiel.models import Dre, Etablissement, Iesg
from app.referentiel.normalisation import normaliser

logger = logging.getLogger(__name__)


class PasUnEleve(Exception):
    pass


async def eleve_de(db: AsyncSession, utilisateur: Utilisateur) -> Eleve:
    if utilisateur.role is not Role.eleve:
        raise PasUnEleve
    eleve = await db.get(Eleve, utilisateur.id)
    if eleve is None:
        raise PasUnEleve
    return eleve


async def club_lie(db: AsyncSession, utilisateur: Utilisateur) -> ClubResume | None:
    """Le club de l'établissement de l'élève (spec 033), quel que soit son statut, ou None s'il n'en a pas encore."""
    eleve = await db.get(Eleve, utilisateur.id) if utilisateur.role is Role.eleve else None
    if eleve is None:
        return None
    club = await db.scalar(
        select(Club).where(Club.etablissement_id == eleve.etablissement_id, Club.etat.in_(CLUB_VIVANT))
    )
    if club is None:
        return None
    return await _resume(db, club, utilisateur)


async def _axes(db: AsyncSession, club_id: UUID) -> list[str]:
    return list(await db.scalars(select(ClubAxe.axe_code).where(ClubAxe.club_id == club_id).order_by(ClubAxe.axe_code)))


async def _resume(db: AsyncSession, club: Club, utilisateur: Utilisateur) -> ClubResume:
    statut = activation.statut_effectif(club, activation.maintenant())
    return ClubResume(
        id=club.id,
        nom=club.nom,
        description=club.description,
        etablissement=await etablissement_rattache(db, club.etablissement_id),
        axes=await _axes(db, club.id),
        statut=statut.value,
        actif_le=club.actif_le,
        regularisation_jusquau=club.regularisation_jusquau if statut is EtatClub.en_regularisation else None,
        president=club.president_id == utilisateur.id,
        version=club.version,
    )


async def mon_club(db: AsyncSession, utilisateur: Utilisateur) -> MonClub:
    from app.clubs.adhesions import mon_adhesion

    club = await club_lie(db, utilisateur)
    return MonClub(club=club, affiliation=await mon_adhesion(db, utilisateur))


def normaliser_nom(nom: str) -> str:
    return " ".join(normaliser(nom).replace("-", " ").split())


# Lecture publique --------------------------------------------------------------------------------------------


def _statut_public(club: Club) -> str:
    return activation.statut_effectif(club, activation.maintenant()).value


async def _club_public(db: AsyncSession, club: Club) -> ClubPublic:
    return ClubPublic(
        id=club.id,
        nom=club.nom,
        etablissement=await etablissement_rattache(db, club.etablissement_id),
        axes=await _axes(db, club.id),
        statut=_statut_public(club),
        actif_le=club.actif_le,
    )


async def clubs_publics(db: AsyncSession) -> list[ClubPublic]:
    """Les clubs en service (actifs ou en régularisation), dans l'ordre de leur première activation."""
    clubs = (await db.scalars(select(Club).where(activation.en_service()).order_by(Club.actif_le, Club.nom))).all()
    return [await _club_public(db, club) for club in clubs]


async def podium(db: AsyncSession, limite: int = 3) -> list[ClubPodium]:
    """Les clubs en service qui ont le plus de points (au moins un), à égalité par nom (spec 021)."""
    lignes = (
        await db.execute(
            select(Club, Etablissement.nom, Dre.nom)
            .join(Etablissement, Etablissement.id == Club.etablissement_id)
            .join(Iesg, Iesg.id == Etablissement.iesg_id)
            .join(Dre, Dre.code == Iesg.dre_code)
            .where(activation.en_service())
        )
    ).all()
    scores = await points.scores_des_clubs(db, [club.id for club, _, _ in lignes])
    classes = sorted(
        ((scores.get(club.id, 0), club, etablissement, dre) for club, etablissement, dre in lignes),
        key=lambda ligne: (-ligne[0], ligne[1].nom.casefold()),
    )
    retenus = [ligne for ligne in classes if ligne[0] > 0][:limite]
    return [
        ClubPodium(rang=rang, id=club.id, nom=club.nom, etablissement=etablissement, dre=dre, points=score)
        for rang, (score, club, etablissement, dre) in enumerate(retenus, start=1)
    ]


async def club_public(db: AsyncSession, club_id: UUID) -> ClubFiche | None:
    club = await db.scalar(select(Club).where(Club.id == club_id, Club.etat.in_(CLUB_VIVANT)))
    if club is None:
        return None
    from app.clubs import fiche

    nombre_encadreurs, _ = await activation.effectifs(db, club.id)
    a_venir, passes = await fiche.evenements_du_club(db, club.id)
    return ClubFiche(
        id=club.id,
        nom=club.nom,
        description=club.description,
        etablissement=await etablissement_rattache(db, club.etablissement_id),
        axes=await _axes(db, club.id),
        statut=_statut_public(club),
        actif_le=club.actif_le,
        actualites=await actualites_du_club(db, club.id),
        points=await fiche.points_du_club(db, club.id),
        nombre_membres=await fiche.nombre_de_membres(db, club.id),
        nombre_encadreurs=nombre_encadreurs,
        encadreurs=await fiche.encadreurs_publics(db, club.id),
        evenements_a_venir=a_venir,
        evenements_passes=passes,
        forums=await fiche.forums_publics(db, club.id),
    )


async def club_par_etablissement(db: AsyncSession, etablissement_id: UUID) -> ClubPublic | None:
    club = await db.scalar(select(Club).where(Club.etat.in_(CLUB_VIVANT), Club.etablissement_id == etablissement_id))
    if club is None:
        return None
    return await _club_public(db, club)


# Président --------------------------------------------------------------------------------------------------


async def club_preside(db: AsyncSession, utilisateur: Utilisateur) -> Club | None:
    """Le club dont cet utilisateur est le président, ou None. Un club suspendu garde son président
    (spec 033)."""
    return await db.scalar(select(Club).where(Club.president_id == utilisateur.id, Club.etat.in_(CLUB_VIVANT)))
