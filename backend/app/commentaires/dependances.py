"""Qui commente un article (specs 025 et 065) : les auteurs d'articles (élève avec son profil, encadrant vérifié) et,
en plus, le visiteur au compte confirmé. Un visiteur ne gagne aucun point et ne rédige pas d'article."""

from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.articles.dependances import auteur
from app.comptes.dependances import utilisateur_courant
from app.comptes.models import Role, Utilisateur
from app.db import get_session


async def commentateur(
    utilisateur: Annotated[Utilisateur, Depends(utilisateur_courant)],
    db: Annotated[AsyncSession, Depends(get_session)],
) -> Utilisateur:
    # Un visiteur connecté a forcément confirmé son e-mail : la connexion le refuse sinon (spec 030).
    if utilisateur.role is Role.visiteur and utilisateur.email_confirme_le is not None:
        return utilisateur
    return await auteur(utilisateur, db)


Commentateur = Annotated[Utilisateur, Depends(commentateur)]
