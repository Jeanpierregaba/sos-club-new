"""Requêtes partagées des clubs (spec 020), sans dépendance vers les services : les modules de service
s'importent entre eux, celui-ci n'importe que des modèles."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import ColumnElement, Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.clubs.models import EtatRattachement, PosteBureau, Rattachement
from app.comptes.models import StatutCompte, Utilisateur
from app.encadreurs.models import Encadreur, EtatVerification


def encadreurs_actifs(club_id: UUID | ColumnElement[UUID]) -> Select[tuple[UUID]]:
    """Les encadrants qui peuvent agir pour ce club : rattachement actif, profil vérifié, compte non suspendu.
    Un encadrant suspendu garde son rattachement, mais ne compte plus (le club peut alors être sans encadrant actif)."""
    return (
        select(Rattachement.encadreur_id)
        .join(Encadreur, Encadreur.utilisateur_id == Rattachement.encadreur_id)
        .join(Utilisateur, Utilisateur.id == Rattachement.encadreur_id)
        .where(
            Rattachement.club_id == club_id,
            Rattachement.etat == EtatRattachement.actif,
            Encadreur.etat == EtatVerification.actif,
            Utilisateur.statut == StatutCompte.actif,
        )
    )


async def poste_de(db: AsyncSession, adhesion_id: UUID) -> PosteBureau | None:
    return await db.scalar(
        select(PosteBureau).where(PosteBureau.adhesion_id == adhesion_id, PosteBureau.retire_le.is_(None))
    )


async def liberer_poste(db: AsyncSession, adhesion_id: UUID, par: UUID | None) -> str | None:
    """Un élève qui quitte le club, ou qui en devient président, rend son poste du bureau (spec 053), renvoyé pour le journal."""
    poste = await poste_de(db, adhesion_id)
    if poste is not None:
        poste.retire_le = datetime.now(UTC)
        poste.retire_par = par
        await db.flush()
        return poste.poste.value
    return None
