"""Routes de l'équipe pour le championnat Génie Imhotep (spec 068) : éditions, inscriptions et résultats.

Chaque route vérifie le droit ; une inscription ou une rencontre hors du périmètre DRE du collaborateur répond 404. Les
éditions, leur clôture et les joueurs primés relèvent du national ; la phase nationale aussi (vérifié au service)."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.catalogue import Action
from app.admin.dependances import Acces, adresse_ip, exiger_permission
from app.db import get_session
from app.genie_imhotep import editions, inscriptions, resultats
from app.genie_imhotep.router import traduire_refus
from app.genie_imhotep.schemas import (
    ClotureGenieEntree,
    DecisionGenieEntree,
    EditionGenieAdmin,
    EditionGenieEntree,
    EditionGenieModification,
    EditionsGenieAdmin,
    InscriptionGenieAdmin,
    InscriptionsGenieAdmin,
    PrimeGenieEntree,
    PrimesGenieAdmin,
    QualificationGenieAdmin,
    QualificationGenieEntree,
    RencontreGenieAdmin,
    RencontreGenieEntree,
    RencontreGenieModification,
    RenvoiGenieEntree,
    ResultatsGenieAdmin,
)

MODULE = "genie_imhotep"
Base = Annotated[AsyncSession, Depends(get_session)]
Lecteur = Annotated[Acces, Depends(exiger_permission(MODULE, Action.consulter))]
Createur = Annotated[Acces, Depends(exiger_permission(MODULE, Action.creer, national=True))]
Organisateur = Annotated[Acces, Depends(exiger_permission(MODULE, Action.modifier, national=True))]
# Les 4 premières phases se saisissent aussi par une DRE, pour ses clubs.
Saisisseur = Annotated[Acces, Depends(exiger_permission(MODULE, Action.modifier))]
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


@router_admin.post("/editions/{edition_id}/clore")
async def clore_edition(
    edition_id: UUID, entree: ClotureGenieEntree, request: Request, acces: Organisateur, db: Base
) -> EditionGenieAdmin:
    with traduire_refus():
        return await resultats.clore(db, acces, edition_id, entree, adresse_ip(request))


# Résultats -----------------------------------------------------------------------------------------------------


@router_admin.get("/editions/{edition_id}/resultats")
async def lire_resultats(edition_id: UUID, acces: Lecteur, db: Base) -> ResultatsGenieAdmin:
    with traduire_refus():
        return await resultats.resultats(db, acces, edition_id)


@router_admin.post("/editions/{edition_id}/rencontres")
async def saisir_rencontre(
    edition_id: UUID, entree: RencontreGenieEntree, request: Request, acces: Saisisseur, db: Base
) -> RencontreGenieAdmin:
    with traduire_refus():
        return await resultats.creer_rencontre(db, acces, edition_id, entree, adresse_ip(request))


@router_admin.patch("/rencontres/{rencontre_id}")
async def corriger_rencontre(
    rencontre_id: UUID, entree: RencontreGenieModification, request: Request, acces: Saisisseur, db: Base
) -> RencontreGenieAdmin:
    with traduire_refus():
        return await resultats.modifier_rencontre(db, acces, rencontre_id, entree, adresse_ip(request))


@router_admin.delete("/rencontres/{rencontre_id}", status_code=status.HTTP_204_NO_CONTENT)
async def supprimer_rencontre(rencontre_id: UUID, version: int, request: Request, acces: Saisisseur, db: Base) -> None:
    with traduire_refus():
        await resultats.supprimer_rencontre(db, acces, rencontre_id, version, adresse_ip(request))


@router_admin.post("/editions/{edition_id}/qualifications")
async def qualifier_sans_rencontre(
    edition_id: UUID, entree: QualificationGenieEntree, request: Request, acces: Saisisseur, db: Base
) -> QualificationGenieAdmin:
    with traduire_refus():
        return await resultats.qualifier(db, acces, edition_id, entree, adresse_ip(request))


@router_admin.delete("/qualifications/{qualification_id}", status_code=status.HTTP_204_NO_CONTENT)
async def retirer_qualification(qualification_id: UUID, request: Request, acces: Saisisseur, db: Base) -> None:
    with traduire_refus():
        await resultats.retirer_qualification(db, acces, qualification_id, adresse_ip(request))


# Joueurs primés ------------------------------------------------------------------------------------------------


@router_admin.get("/editions/{edition_id}/primes")
async def lister_primes(edition_id: UUID, acces: Lecteur, db: Base) -> PrimesGenieAdmin:
    with traduire_refus():
        return await resultats.liste_primes(db, acces, edition_id)


@router_admin.post("/editions/{edition_id}/primes", status_code=status.HTTP_204_NO_CONTENT)
async def primer_joueur(
    edition_id: UUID, entree: PrimeGenieEntree, request: Request, acces: Organisateur, db: Base
) -> None:
    with traduire_refus():
        await resultats.primer(db, acces, edition_id, entree, adresse_ip(request))


@router_admin.delete("/primes/{prime_id}", status_code=status.HTTP_204_NO_CONTENT)
async def retirer_prime(prime_id: UUID, request: Request, acces: Organisateur, db: Base) -> None:
    with traduire_refus():
        await resultats.retirer_prime(db, acces, prime_id, adresse_ip(request))
