"""Routes de l'équipe pour le championnat Génie Imhotep (spec 068) : éditions et inscriptions.

Chaque route vérifie le droit ; une inscription hors du périmètre DRE du collaborateur répond 404. Les éditions se
créent et se modifient au niveau national seulement."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.catalogue import Action
from app.admin.dependances import Acces, adresse_ip, exiger_permission
from app.db import get_session
from app.genie_imhotep import editions, inscriptions
from app.genie_imhotep.router import traduire_refus
from app.genie_imhotep.schemas import (
    DecisionGenieEntree,
    EditionGenieAdmin,
    EditionGenieEntree,
    EditionGenieModification,
    EditionsGenieAdmin,
    InscriptionGenieAdmin,
    InscriptionsGenieAdmin,
    RenvoiGenieEntree,
)

MODULE = "genie_imhotep"
Base = Annotated[AsyncSession, Depends(get_session)]
Lecteur = Annotated[Acces, Depends(exiger_permission(MODULE, Action.consulter))]
Createur = Annotated[Acces, Depends(exiger_permission(MODULE, Action.creer, national=True))]
Organisateur = Annotated[Acces, Depends(exiger_permission(MODULE, Action.modifier, national=True))]
Decideur = Annotated[Acces, Depends(exiger_permission(MODULE, Action.approuver))]
Exportateur = Annotated[Acces, Depends(exiger_permission(MODULE, Action.exporter))]

router_admin = APIRouter(prefix="/admin/genie-imhotep", tags=["admin"])


# Éditions ------------------------------------------------------------------------------------------------------


@router_admin.get("/editions")
async def lister_editions(acces: Lecteur, db: Base) -> EditionsGenieAdmin:
    return await editions.liste(db, acces)


@router_admin.post("/editions")
async def creer_edition(entree: EditionGenieEntree, request: Request, acces: Createur, db: Base) -> EditionGenieAdmin:
    with traduire_refus():
        return await editions.creer(db, acces, entree, adresse_ip(request))


@router_admin.get("/editions/{edition_id}")
async def lire_edition(edition_id: UUID, acces: Lecteur, db: Base) -> EditionGenieAdmin:
    with traduire_refus():
        return await editions.detail(db, acces, edition_id)


@router_admin.patch("/editions/{edition_id}")
async def modifier_edition(
    edition_id: UUID, entree: EditionGenieModification, request: Request, acces: Organisateur, db: Base
) -> EditionGenieAdmin:
    with traduire_refus():
        return await editions.modifier(db, acces, edition_id, entree, adresse_ip(request))


# Inscriptions --------------------------------------------------------------------------------------------------


@router_admin.get("/editions/{edition_id}/inscriptions")
async def lister_inscriptions(edition_id: UUID, acces: Lecteur, db: Base) -> InscriptionsGenieAdmin:
    with traduire_refus():
        return await inscriptions.liste(db, acces, edition_id)


@router_admin.get("/editions/{edition_id}/export.csv", response_class=Response)
async def exporter_inscriptions(edition_id: UUID, request: Request, acces: Exportateur, db: Base) -> Response:
    with traduire_refus():
        octets = await inscriptions.exporter_csv(db, acces, edition_id, adresse_ip(request))
    return Response(
        content=octets,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="genie-imhotep-inscriptions.csv"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router_admin.get("/inscriptions/{inscription_id}")
async def lire_inscription(inscription_id: UUID, acces: Lecteur, db: Base) -> InscriptionGenieAdmin:
    with traduire_refus():
        return await inscriptions.detail(db, acces, inscription_id)


@router_admin.post("/inscriptions/{inscription_id}/valider")
async def valider_inscription(
    inscription_id: UUID, entree: DecisionGenieEntree, request: Request, acces: Decideur, db: Base
) -> InscriptionGenieAdmin:
    with traduire_refus():
        return await inscriptions.valider(db, acces, inscription_id, entree, adresse_ip(request))


@router_admin.post("/inscriptions/{inscription_id}/renvoyer")
async def renvoyer_inscription(
    inscription_id: UUID, entree: RenvoiGenieEntree, request: Request, acces: Decideur, db: Base
) -> InscriptionGenieAdmin:
    with traduire_refus():
        return await inscriptions.renvoyer(db, acces, inscription_id, entree, adresse_ip(request))
