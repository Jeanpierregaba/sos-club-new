"""Rattachements des encadrants (spec 020, 033) : qui peut agir comme encadreur. Le rattachement lui-même suit
l'établissement (`affiliations.py`)."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.comptes.inscription import Refus
from app.comptes.models import Role, Utilisateur
from app.encadreurs.models import Encadreur, EtatVerification


async def encadreur_actif(db: AsyncSession, utilisateur: Utilisateur) -> Encadreur:
    encadreur = await db.get(Encadreur, utilisateur.id) if utilisateur.role is Role.encadreur else None
    if encadreur is None or encadreur.etat is not EtatVerification.actif:
        raise Refus("Cet espace est réservé aux encadrants dont le compte est actif.", 403)
    return encadreur
