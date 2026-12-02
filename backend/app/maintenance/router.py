"""Routes du mode maintenance (spec 047) et de l'annonce du site officiel (spec 054)."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.catalogue import Action
from app.admin.dependances import Acces, adresse_ip, exiger_permission
from app.admin.journal import journaliser
from app.config import settings
from app.db import get_session
from app.maintenance import service
from app.maintenance.dependances import annonce_pour
from app.maintenance.schemas import EtatAnnonce, EtatMaintenance, EtatSitePublic, MiseAJourAnnonce, MiseAJourMaintenance

Base = Annotated[AsyncSession, Depends(get_session)]
# Module « maintenance » (spec 060) : il touche tout le site, donc au niveau national seulement.
Lecteur = Annotated[Acces, Depends(exiger_permission("maintenance", Action.consulter, national=True))]
Gestionnaire = Annotated[Acces, Depends(exiger_permission("maintenance", Action.modifier, national=True))]

router = APIRouter(tags=["maintenance"])
router_admin = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/etat-site", response_model=EtatSitePublic)
async def etat_site(db: Base, request: Request) -> EtatSitePublic:
    """Indique au client si la maintenance est active, et si l'annonce du site officiel s'applique à lui. Exempté de
    la garde de maintenance."""
    return EtatSitePublic(
        maintenance=await service.maintenance_active(db),
        site_officiel=settings.site_officiel if await annonce_pour(db, request) else None,
    )


@router_admin.get("/maintenance", response_model=EtatMaintenance)
async def lire_maintenance(_: Lecteur, db: Base) -> EtatMaintenance:
    etat = await service.etat_actuel(db)
    return EtatMaintenance.model_validate(etat)


@router_admin.put("/maintenance", response_model=EtatMaintenance)
async def changer_maintenance(
    entree: MiseAJourMaintenance, acces: Gestionnaire, db: Base, request: Request
) -> EtatMaintenance:
    etat = await service.etat_verrouille(db)
    if etat.maintenance_active != entree.maintenance_active:
        etat = await service.definir_maintenance(db, entree.maintenance_active, acces.utilisateur.id)
        journaliser(
            db,
            "maintenance_activee" if entree.maintenance_active else "maintenance_desactivee",
            acces.utilisateur,
            cible_type="etat_site",
            cible_id="1",
            adresse_ip=adresse_ip(request),
        )
        await db.commit()
    service.invalider_cache()
    return EtatMaintenance.model_validate(etat)


async def preprod_seulement() -> None:
    if not service.annonce_possible():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Page introuvable.")


@router_admin.get("/annonce-site-officiel", response_model=EtatAnnonce, dependencies=[Depends(preprod_seulement)])
async def lire_annonce(_: Lecteur, db: Base) -> EtatAnnonce:
    return EtatAnnonce.model_validate(await service.etat_actuel(db))


@router_admin.put("/annonce-site-officiel", response_model=EtatAnnonce, dependencies=[Depends(preprod_seulement)])
async def changer_annonce(entree: MiseAJourAnnonce, acces: Gestionnaire, db: Base, request: Request) -> EtatAnnonce:
    etat = await service.etat_verrouille(db)
    if etat.annonce_active != entree.annonce_active:
        etat = await service.definir_annonce(db, entree.annonce_active, acces.utilisateur.id)
        journaliser(
            db,
            "annonce_activee" if entree.annonce_active else "annonce_desactivee",
            acces.utilisateur,
            cible_type="etat_site",
            cible_id="1",
            adresse_ip=adresse_ip(request),
        )
        await db.commit()
    service.invalider_cache()
    return EtatAnnonce.model_validate(etat)
