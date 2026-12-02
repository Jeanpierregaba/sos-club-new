from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.activite.suivi import noter_presence
from app.comptes.models import Role, StatutCompte, Utilisateur
from app.comptes.service import utilisateur_de_la_session
from app.config import settings
from app.db import get_session

METHODES_SANS_EFFET = {"GET", "HEAD", "OPTIONS"}


async def verifier_origine(request: Request) -> None:
    """Refuse les écritures venues d'un autre site (CSRF). Un appel sans Origin ne vient pas d'un navigateur."""
    if request.method in METHODES_SANS_EFFET:
        return
    origine = request.headers.get("origin")
    if origine is not None and origine != settings.site_origine:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Cette action ne peut venir que du site.")


# Spec 063 : pendant le délai d'un effacement demandé, le compte ne lit que son état et peut le garder.
CHEMINS_EN_EFFACEMENT = {"/api/comptes/moi", "/api/comptes/effacement"}


async def utilisateur_courant(request: Request, db: Annotated[AsyncSession, Depends(get_session)]) -> Utilisateur:
    jeton = request.cookies.get(settings.cookie_session)
    utilisateur = await utilisateur_de_la_session(db, jeton, en_effacement=True) if jeton else None
    # Le jeton d'un joueur sans compte (spec 031) ne vaut que pour /jeux/quiz, jamais comme session.
    if utilisateur is None or utilisateur.role is Role.invite:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Connecte-toi pour continuer.")
    if utilisateur.statut is StatutCompte.effacement:
        if request.url.path not in CHEMINS_EN_EFFACEMENT:
            prevu = utilisateur.effacement_prevu_le
            date = prevu.strftime("%d/%m/%Y") if prevu else "bientôt"
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                f"Ton compte sera effacé le {date}. Garde-le d'abord pour continuer à utiliser le site.",
            )
        return utilisateur
    await _presence(db, utilisateur)
    return utilisateur


def exiger_role(*roles: Role) -> Callable[..., Awaitable[Utilisateur]]:
    async def verifier_role(utilisateur: Annotated[Utilisateur, Depends(utilisateur_courant)]) -> Utilisateur:
        if utilisateur.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Tu n'as pas accès à cette page.")
        return utilisateur

    return verifier_role


async def utilisateur_facultatif(
    request: Request, db: Annotated[AsyncSession, Depends(get_session)]
) -> Utilisateur | None:
    """L'utilisateur connecté, ou None pour un visiteur : pour une route publique qui en fait plus pour un compte."""
    jeton = request.cookies.get(settings.cookie_session)
    utilisateur = await utilisateur_de_la_session(db, jeton) if jeton else None
    if utilisateur is None or utilisateur.role is Role.invite:
        return None
    await _presence(db, utilisateur)
    return utilisateur


async def _presence(db: AsyncSession, utilisateur: Utilisateur) -> None:
    """La semaine d'activité d'un compte, pour la rétention (spec 051) ; l'équipe n'est pas comptée."""
    if utilisateur.role is not Role.admin:
        await noter_presence(db, utilisateur.id)
