"""Affiliations des élèves (spec 020, 033) : leur lecture par l'élève et la liste des membres. Les décisions sont dans
`affiliations.py` ; aucune ligne de points n'est écrite ici."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.clubs.models import (
    ADHESION_EN_COURS,
    CLUB_VIVANT,
    Adhesion,
    Club,
    EtatAdhesion,
    Poste,
    PosteBureau,
    Rattachement,
)
from app.clubs.requetes import encadreurs_actifs
from app.clubs.schemas import AdhesionResume, EncadreurDuClub, MembreClub, MembresDuClub
from app.comptes.inscription import Refus
from app.comptes.models import Utilisateur
from app.eleves.models import Eleve
from app.encadreurs.models import Encadreur

VIOLATION_UNICITE = "23505"
DEJA_TRAITEE = "Cette demande a déjà été traitée : recharge la page."


async def club_vivant(db: AsyncSession, club_id: UUID) -> Club:
    """Le club, quel que soit son statut calculé (spec 033) ; 404 pour un ancien club refusé ou en attente."""
    club = await db.scalar(select(Club).where(Club.id == club_id, Club.etat.in_(CLUB_VIVANT)))
    if club is None:
        raise Refus("Ce club est introuvable.", 404)
    return club


async def resume(db: AsyncSession, adhesion: Adhesion) -> AdhesionResume:
    club = await db.get(Club, adhesion.club_id)
    return AdhesionResume(
        id=adhesion.id,
        club_id=adhesion.club_id,
        club_nom=club.nom if club else "",
        etat=adhesion.etat.value,
        demande_le=adhesion.demande_le,
        motif_refus=adhesion.motif_refus,
        motif_retrait=adhesion.motif_retrait,
        version=adhesion.version,
    )


async def mon_adhesion(db: AsyncSession, utilisateur: Utilisateur) -> AdhesionResume | None:
    """L'adhésion en cours de l'élève, sinon la dernière terminée : un motif de refus reste lisible."""
    adhesion = await db.scalar(
        select(Adhesion)
        .where(Adhesion.eleve_id == utilisateur.id)
        .order_by(Adhesion.etat.in_(ADHESION_EN_COURS).desc(), Adhesion.demande_le.desc())
        .limit(1)
    )
    return await resume(db, adhesion) if adhesion else None


# Liste des membres et changement d'établissement -------------------------------------------------------------


async def postes_du_club(db: AsyncSession, club_id: UUID) -> dict[UUID, Poste]:
    """Les postes du bureau en cours, par adhésion (spec 053)."""
    lignes = await db.execute(
        select(PosteBureau.adhesion_id, PosteBureau.poste).where(
            PosteBureau.club_id == club_id, PosteBureau.retire_le.is_(None)
        )
    )
    return {adhesion_id: poste for adhesion_id, poste in lignes}


async def liste_membres(db: AsyncSession, club: Club) -> MembresDuClub:
    """Les membres actifs du club, le président en tête, puis par pseudonyme ; et ses encadreurs rattachés."""
    lignes = await db.execute(
        select(Adhesion, Eleve.pseudonyme)
        .join(Eleve, Eleve.utilisateur_id == Adhesion.eleve_id)
        .where(Adhesion.club_id == club.id, Adhesion.etat == EtatAdhesion.active)
    )
    postes = await postes_du_club(db, club.id)
    membres = [
        MembreClub(
            id=adhesion.id,
            pseudonyme=pseudo,
            depuis=adhesion.decide_le or adhesion.demande_le,
            president=adhesion.eleve_id == club.president_id,
            poste=postes.get(adhesion.id),
            version=adhesion.version,
        )
        for adhesion, pseudo in lignes.all()
    ]
    encadreurs = await db.execute(
        select(Rattachement, Utilisateur, Encadreur)
        .join(Utilisateur, Utilisateur.id == Rattachement.encadreur_id)
        .join(Encadreur, Encadreur.utilisateur_id == Rattachement.encadreur_id)
        .where(Rattachement.id.in_(encadreurs_actifs(club.id).with_only_columns(Rattachement.id)))
        .order_by(Utilisateur.nom, Utilisateur.prenom)
    )
    return MembresDuClub(
        membres=sorted(membres, key=lambda m: (not m.president, m.pseudonyme.casefold())),
        encadreurs=[
            EncadreurDuClub(
                id=rattachement.id,
                prenom=compte.prenom,
                nom=compte.nom,
                fonction=encadreur.fonction.value,
                version=rattachement.version,
            )
            for rattachement, compte, encadreur in encadreurs.all()
        ],
    )


async def membres_du_club(db: AsyncSession, utilisateur: Utilisateur, club_id: UUID) -> MembresDuClub:
    """La liste n'est visible que du président, des membres et des encadreurs rattachés ; pour tout autre, le
    club n'existe pas (404) : rien n'indique qu'il y aurait une liste à voir."""
    club = await club_vivant(db, club_id)
    membre = await db.scalar(
        select(Adhesion.id).where(
            Adhesion.club_id == club.id, Adhesion.eleve_id == utilisateur.id, Adhesion.etat == EtatAdhesion.active
        )
    )
    encadreur = await db.scalar(encadreurs_actifs(club.id).where(Rattachement.encadreur_id == utilisateur.id))
    if club.president_id != utilisateur.id and membre is None and encadreur is None:
        raise Refus("Ce club est introuvable.", 404)
    return await liste_membres(db, club)
