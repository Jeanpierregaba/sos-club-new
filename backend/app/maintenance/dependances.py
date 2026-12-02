"""Garde de maintenance (spec 047) : bloque le site sauf exemptions, super-administrateurs et titulaires de
« Maintenance : modifier » (spec 060). Et garde de l'annonce du
site officiel (spec 054), sur la preprod."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.double_auth import double_auth_active
from app.admin.models import Collaborateur, Permission
from app.comptes.models import Role, StatutCompte, Utilisateur
from app.comptes.service import utilisateur_de_la_session
from app.config import settings
from app.db import get_session
from app.maintenance import service

MESSAGE_MAINTENANCE = "Le site est en maintenance. Réessaie plus tard."
MESSAGE_ANNONCE = "Le site officiel des Clubs Santé est en ligne sur clubsante.org."

# Chemins API autorisés pendant la maintenance, pour qu'un collaborateur qui la gère puisse se connecter.
_EXEMPTIONS = {
    ("POST", "/api/comptes/connexion"),
    ("POST", "/api/comptes/connexion/code"),
    ("POST", "/api/comptes/deconnexion"),
    ("GET", "/api/comptes/moi"),
    ("GET", "/api/etat-site"),
}

# Pendant l'annonce, un collaborateur peut aussi activer son invitation, choisir un nouveau mot de passe ou
# confirmer sa nouvelle adresse.
_EXEMPTIONS_ANNONCE = _EXEMPTIONS | {
    ("POST", "/api/activation/info"),
    ("POST", "/api/activation"),
    ("POST", "/api/comptes/mot-de-passe-oublie"),
    ("POST", "/api/comptes/mot-de-passe-oublie/verification"),
    ("POST", "/api/comptes/mot-de-passe-oublie/choix"),
    ("POST", "/api/courriel/confirmation/info"),
    ("POST", "/api/courriel/confirmation"),
}

# Les comptes de `app.seed_preprod`, par leur identifiant exact (un test compare les deux listes).
COMPTES_DE_TEST = frozenset({"preprod.admin", "preprod.encadreur", "preprod.eleve", "preprod.president"})


def _maintenance() -> HTTPException:
    # `raison` permet au client de distinguer la maintenance d'une indisponibilité ordinaire.
    return HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, MESSAGE_MAINTENANCE, headers={"X-Raison": "maintenance"})


def _annonce() -> HTTPException:
    return HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, MESSAGE_ANNONCE, headers={"X-Raison": "site_officiel"})


async def _utilisateur(db: AsyncSession, request: Request) -> Utilisateur | None:
    """Le compte connecté, actif (un compte suspendu n'a pas de passage)."""
    jeton = request.cookies.get(settings.cookie_session)
    return await utilisateur_de_la_session(db, jeton) if jeton else None


async def _collaborateur(db: AsyncSession, utilisateur: Utilisateur) -> Collaborateur | None:
    """Son profil de l'administration, si son accès n'est pas terminé."""
    if utilisateur.role is not Role.admin or utilisateur.statut is not StatutCompte.actif:
        return None
    collaborateur = await db.scalar(select(Collaborateur).where(Collaborateur.utilisateur_id == utilisateur.id))
    if collaborateur is None or (collaborateur.fin_acces and collaborateur.fin_acces <= datetime.now(UTC)):
        return None
    return collaborateur


async def passe_la_maintenance(db: AsyncSession, collaborateur: Collaborateur) -> bool:
    """Le super-administrateur, ou qui peut lever la maintenance : « Maintenance : modifier », au niveau national, avec
    la double authentification active (spec 060). Sinon il ne pourrait plus la lever. Relu à chaque requête."""
    if collaborateur.super_admin:
        return True
    if collaborateur.perimetre_dre is not None:
        return False
    droit = await db.scalar(
        select(Permission.module).where(
            Permission.collaborateur_id == collaborateur.id,
            Permission.module == "maintenance",
            Permission.action == "modifier",
        )
    )
    return droit is not None and await double_auth_active(db, collaborateur.utilisateur_id)


async def _passe_la_maintenance(db: AsyncSession, request: Request) -> bool:
    utilisateur = await _utilisateur(db, request)
    collaborateur = await _collaborateur(db, utilisateur) if utilisateur else None
    return collaborateur is not None and await passe_la_maintenance(db, collaborateur)


async def annonce_pour(db: AsyncSession, request: Request) -> bool:
    """L'annonce du site officiel s'applique-t-elle à celui qui demande ? L'équipe et les comptes de test gardent la
    bêta (spec 054)."""
    if not await service.annonce_active(db):
        return False
    utilisateur = await _utilisateur(db, request)
    if utilisateur is None:
        return True
    return utilisateur.identifiant not in COMPTES_DE_TEST and await _collaborateur(db, utilisateur) is None


async def verifier_maintenance(request: Request, db: Annotated[AsyncSession, Depends(get_session)]) -> None:
    chemin = (request.method, request.url.path)
    try:
        if await service.maintenance_active(db):
            if chemin not in _EXEMPTIONS and not await _passe_la_maintenance(db, request):
                raise _maintenance()
        elif chemin not in _EXEMPTIONS_ANNONCE and await annonce_pour(db, request):
            raise _annonce()
    except HTTPException:
        raise
    except Exception:  # noqa: BLE001 - échec fermé : ne jamais ouvrir le site sur erreur inattendue
        raise _maintenance() from None
