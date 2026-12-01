"""Relecture de l'auteur pendant l'opération (spec 059)."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.dependances import Acces
from app.admin.erreurs import Refus
from app.admin.models import Collaborateur
from app.comptes.models import StatutCompte, Utilisateur


async def toujours_super_admin(db: AsyncSession, auteur: Acces) -> None:
    """Le droit est contrôlé au début de la requête ; après l'attente d'un verrou ou d'un e-mail, l'auteur a pu être
    retiré ou suspendu."""
    toujours = await db.scalar(
        select(Collaborateur.id)
        .join(Utilisateur, Utilisateur.id == Collaborateur.utilisateur_id)
        .where(
            Collaborateur.id == auteur.collaborateur.id,
            Collaborateur.super_admin.is_(True),
            Utilisateur.statut == StatutCompte.actif,
        )
    )
    if toujours is None:
        raise Refus("Tu n'es plus super-administrateur.", 403)
