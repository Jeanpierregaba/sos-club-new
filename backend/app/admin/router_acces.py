"""Rôles, comptes et super-administrateurs (spec 059). Tout est réservé au super-administrateur, sauf la confirmation
d'une adresse, ouverte à qui tient le lien."""

from collections.abc import Awaitable
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin import collaborateurs, comptes_collaborateurs, double_auth, roles, super_admins
from app.admin.dependances import Acces, adresse_ip, exiger_super_admin, exiger_super_admin_pour
from app.admin.erreurs import Introuvable, Refus
from app.admin.router import verifier_avec_limite
from app.admin.schemas import (
    ApercuRole,
    CollaborateurDetail,
    CompteEntree,
    ConfirmationEmailInfo,
    EmailChange,
    EmailEntree,
    JetonEntree,
    MotifEntree,
    RetraitSuperAdminEntree,
    RoleApercuEntree,
    RoleDetail,
    RoleEntree,
    RoleModifEntree,
    RoleResume,
    SuperAdminEntree,
)
from app.db import get_session

router = APIRouter(prefix="/admin", tags=["admin"])
router_courriel = APIRouter(prefix="/courriel/confirmation", tags=["admin"])

Base = Annotated[AsyncSession, Depends(get_session)]
SuperAdmin = Annotated[Acces, Depends(exiger_super_admin)]
GestionRoles = Annotated[Acces, Depends(exiger_super_admin_pour("roles:gerer"))]


async def _faire[T](operation: Awaitable[T], introuvable: str) -> T:
    try:
        return await operation
    except Introuvable:
        raise HTTPException(status.HTTP_404_NOT_FOUND, introuvable) from None
    except Refus as erreur:
        raise HTTPException(erreur.statut, str(erreur)) from None


async def _role[T](operation: Awaitable[T]) -> T:
    return await _faire(operation, "Rôle introuvable.")


async def _collaborateur[T](operation: Awaitable[T]) -> T:
    return await _faire(operation, "Collaborateur introuvable.")


async def _exiger_code(db: AsyncSession, acces: Acces, request: Request, code: str) -> None:
    await verifier_avec_limite(db, acces, request, lambda: double_auth.verifier_code(db, acces.utilisateur, code))
    # Le code est consommé quoi qu'il arrive ensuite, et son verrou n'est pas gardé pendant l'opération.
    await db.commit()


# Rôles ------------------------------------------------------------------------------------------------------


@router.get("/roles")
async def lister_roles(_: GestionRoles, db: Base) -> list[RoleResume]:
    return await roles.lister(db)


@router.post("/roles", status_code=status.HTTP_201_CREATED)
async def creer_role(entree: RoleEntree, acces: GestionRoles, db: Base, request: Request) -> RoleDetail:
    return await _role(roles.creer(db, acces, entree, adresse_ip(request)))


@router.get("/roles/{role_id}")
async def voir_role(role_id: UUID, _: GestionRoles, db: Base) -> RoleDetail:
    return await _role(roles.detail(db, role_id))


@router.put("/roles/{role_id}")
async def modifier_role(
    role_id: UUID, entree: RoleModifEntree, acces: GestionRoles, db: Base, request: Request
) -> RoleDetail:
    return await _role(roles.modifier(db, acces, role_id, entree, adresse_ip(request)))


@router.post("/roles/{role_id}/apercu")
async def apercu_role(role_id: UUID, entree: RoleApercuEntree, _: GestionRoles, db: Base) -> ApercuRole:
    return await _role(roles.apercu(db, role_id, entree))


@router.post("/roles/{role_id}/desactiver")
async def desactiver_role(
    role_id: UUID, entree: MotifEntree, acces: GestionRoles, db: Base, request: Request
) -> RoleDetail:
    return await _role(roles.changer_actif(db, acces, role_id, False, entree.motif, adresse_ip(request)))


@router.post("/roles/{role_id}/reactiver")
async def reactiver_role(
    role_id: UUID, entree: MotifEntree, acces: GestionRoles, db: Base, request: Request
) -> RoleDetail:
    return await _role(roles.changer_actif(db, acces, role_id, True, entree.motif, adresse_ip(request)))


# Compte d'un collaborateur ----------------------------------------------------------------------------------


@router.put("/collaborateurs/{collaborateur_id}/compte")
async def modifier_compte(
    collaborateur_id: UUID, entree: CompteEntree, acces: SuperAdmin, db: Base, request: Request
) -> CollaborateurDetail:
    modifie = await _collaborateur(
        comptes_collaborateurs.modifier(db, acces, collaborateur_id, entree, adresse_ip(request))
    )
    return await collaborateurs.detail(db, modifie)


@router.post("/collaborateurs/{collaborateur_id}/email")
async def changer_email(
    collaborateur_id: UUID, entree: EmailEntree, acces: SuperAdmin, db: Base, request: Request
) -> EmailChange:
    await _exiger_code(db, acces, request, entree.code)
    modifie, lien = await _collaborateur(
        comptes_collaborateurs.changer_email(db, acces, collaborateur_id, entree, adresse_ip(request))
    )
    return EmailChange(
        collaborateur=await collaborateurs.detail(db, modifie), lien_de_test=collaborateurs.lien_de_test(lien)
    )


@router.post("/collaborateurs/{collaborateur_id}/email/annuler")
async def annuler_email(
    collaborateur_id: UUID, entree: MotifEntree, acces: SuperAdmin, db: Base, request: Request
) -> CollaborateurDetail:
    modifie = await _collaborateur(
        comptes_collaborateurs.annuler(db, acces, collaborateur_id, entree.motif, adresse_ip(request))
    )
    return await collaborateurs.detail(db, modifie)


# Super-administrateurs --------------------------------------------------------------------------------------


@router.post("/collaborateurs/{collaborateur_id}/super-admin")
async def nommer_super_admin(
    collaborateur_id: UUID, entree: SuperAdminEntree, acces: SuperAdmin, db: Base, request: Request
) -> CollaborateurDetail:
    await _exiger_code(db, acces, request, entree.code)
    modifie = await _collaborateur(super_admins.nommer(db, acces, collaborateur_id, entree, adresse_ip(request)))
    return await collaborateurs.detail(db, modifie)


@router.post("/collaborateurs/{collaborateur_id}/super-admin/retirer")
async def retirer_super_admin(
    collaborateur_id: UUID, entree: RetraitSuperAdminEntree, acces: SuperAdmin, db: Base, request: Request
) -> CollaborateurDetail:
    await _exiger_code(db, acces, request, entree.code)
    modifie = await _collaborateur(super_admins.retirer(db, acces, collaborateur_id, entree, adresse_ip(request)))
    return await collaborateurs.detail(db, modifie)


# Confirmation d'une adresse (public, avec le jeton dans le corps) -------------------------------------------

LIEN_INVALIDE = "Ce lien a expiré ou a déjà servi. Demande un nouveau lien à un super-administrateur."


@router_courriel.post("/info")
async def info_confirmation(entree: JetonEntree, response: Response, db: Base) -> ConfirmationEmailInfo:
    response.headers["Cache-Control"] = "no-store"
    try:
        prenom, email = await comptes_collaborateurs.info(db, entree.jeton)
    except comptes_collaborateurs.LienInvalide:
        raise HTTPException(status.HTTP_410_GONE, LIEN_INVALIDE) from None
    return ConfirmationEmailInfo(prenom=prenom, email=email)


@router_courriel.post("", status_code=status.HTTP_204_NO_CONTENT)
async def confirmer_email(entree: JetonEntree, db: Base, request: Request) -> None:
    try:
        await comptes_collaborateurs.confirmer(db, entree.jeton, adresse_ip(request))
    except comptes_collaborateurs.LienInvalide:
        raise HTTPException(status.HTTP_410_GONE, LIEN_INVALIDE) from None
    except Refus as erreur:
        raise HTTPException(erreur.statut, str(erreur)) from None
