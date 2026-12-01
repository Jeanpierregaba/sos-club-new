"""Qui peut jouer (spec 027) : un élève au compte actif, ou un encadreur vérifié. Un collaborateur ne joue qu'en
mode test, depuis l'espace admin. Un visiteur confirmé (spec 030) joue aux quiz « jeux », sans points ni
certification. Depuis la spec 053, un élève restreint ne joue plus. La certification (spec 057) est le parcours des seuls
élèves, membres d'un club : un encadreur joue aux quiz « jeux », sans points."""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.comptes.dependances import utilisateur_courant
from app.comptes.models import Role, StatutCompte, Utilisateur
from app.db import get_session
from app.eleves import statut as statut_eleve
from app.encadreurs.models import Encadreur, EtatVerification

MESSAGE = "Les quiz sont réservés aux comptes inscrits."
MESSAGE_CERTIFICATION = "La certification Génie Imhotep est réservée aux élèves des Clubs Santé."


async def peut_jouer(db: AsyncSession, utilisateur: Utilisateur) -> bool:
    if utilisateur.role is Role.visiteur:
        return utilisateur.statut is StatutCompte.actif and utilisateur.email_confirme_le is not None
    if utilisateur.role is Role.eleve:
        return utilisateur.statut is StatutCompte.actif and not (await statut_eleve.droits(db, utilisateur)).restreint
    if utilisateur.role is Role.encadreur and utilisateur.statut is StatutCompte.actif:
        encadreur = await db.get(Encadreur, utilisateur.id)
        return encadreur is not None and encadreur.etat is EtatVerification.actif
    return False


async def refuser_restreint(db: AsyncSession, utilisateur: Utilisateur) -> None:
    """403 avec sa raison pour un élève dont la fiche est incomplète après le délai (spec 053)."""
    if utilisateur.role is Role.eleve and (await statut_eleve.droits(db, utilisateur)).restreint:
        raise statut_eleve.refus_fiche()


async def peut_certifier(db: AsyncSession, utilisateur: Utilisateur) -> bool:
    """Un élève seulement (spec 057), membre d'un club et non restreint."""
    if utilisateur.role is not Role.eleve or utilisateur.statut is not StatutCompte.actif:
        return False
    return (await statut_eleve.droits(db, utilisateur)).gagne


async def joueur_actif(
    utilisateur: Annotated[Utilisateur, Depends(utilisateur_courant)],
    db: Annotated[AsyncSession, Depends(get_session)],
) -> Utilisateur:
    await refuser_restreint(db, utilisateur)
    if not await peut_jouer(db, utilisateur):
        raise HTTPException(status.HTTP_403_FORBIDDEN, MESSAGE)
    return utilisateur


Joueur = Annotated[Utilisateur, Depends(joueur_actif)]


async def candidat_certification(
    utilisateur: Annotated[Utilisateur, Depends(utilisateur_courant)],
    db: Annotated[AsyncSession, Depends(get_session)],
) -> Utilisateur:
    await refuser_restreint(db, utilisateur)
    if not await peut_certifier(db, utilisateur):
        if utilisateur.role is Role.eleve and utilisateur.statut is StatutCompte.actif:
            raise statut_eleve.refus_non_membre()
        raise HTTPException(status.HTTP_403_FORBIDDEN, MESSAGE_CERTIFICATION)
    return utilisateur


Candidat = Annotated[Utilisateur, Depends(candidat_certification)]
