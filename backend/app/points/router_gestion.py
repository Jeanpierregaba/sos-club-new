"""Le module « Classement » (spec 079) sous /admin/classement : super-administrateur seulement, double
authentification comprise."""

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.dependances import Acces, adresse_ip, exiger_super_admin_pour
from app.comptes.inscription import Refus
from app.db import get_session
from app.points import gestion
from app.points.classements import Categorie, Periode
from app.points.gestion import EtatLigne, Tri
from app.points.schemas_gestion import (
    BilanLot,
    ClassementGestion,
    DecisionsClassement,
    DemandesClassement,
    GesteEntree,
    LotClassementEntree,
    ResumeClassement,
)
from app.validations.models import TYPES_CLASSEMENT, CauseDemande, TypeDemande

router = APIRouter(prefix="/admin/classement", tags=["admin"])
Base = Annotated[AsyncSession, Depends(get_session)]
SuperAdmin = Annotated[Acces, Depends(exiger_super_admin_pour("classement:gerer"))]
Recherche = Annotated[str | None, Query(max_length=100)]
Page = Annotated[int, Query(ge=1, le=10_000)]


@router.get("")
async def lister(
    _: SuperAdmin,
    db: Base,
    categorie: Categorie = Categorie.eleves,
    periode: Periode = Periode.semestre,
    recherche: Recherche = None,
    dre: Annotated[list[str] | None, Query(max_length=20)] = None,
    iesg: Annotated[list[UUID] | None, Query(max_length=50)] = None,
    etablissement: Annotated[list[UUID] | None, Query(max_length=50)] = None,
    club: Annotated[list[UUID] | None, Query(max_length=50)] = None,
    etat: Annotated[list[EtatLigne] | None, Query()] = None,
    cause: Annotated[list[CauseDemande] | None, Query()] = None,
    points_min: Annotated[float | None, Query(ge=0)] = None,
    points_max: Annotated[float | None, Query(ge=0)] = None,
    rang_min: Annotated[int | None, Query(ge=1)] = None,
    rang_max: Annotated[int | None, Query(ge=1)] = None,
    du: date | None = None,
    au: date | None = None,
    tri: Tri = Tri.rang,
    inverse: bool = False,
    page: Page = 1,
) -> ClassementGestion:
    filtres = gestion.Filtres(
        categorie=categorie, periode=periode, recherche=recherche, dres=tuple(dre or ()), iesgs=tuple(iesg or ()),
        etablissements=tuple(etablissement or ()), clubs=tuple(club or ()), etats=tuple(etat or ()),
        causes=tuple(cause or ()), points_min=points_min, points_max=points_max, rang_min=rang_min,
        rang_max=rang_max, du=du, au=au, tri=tri, inverse=inverse, page=page,
    )  # fmt: skip
    if du and au and du > au:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "La date de début doit précéder la date de fin.")
    lignes, total, semestre = await gestion.lister(db, filtres)
    return ClassementGestion(
        categorie=categorie,
        periode=periode,
        semestre=semestre.libelle if semestre else None,
        lignes=lignes,  # type: ignore[arg-type]
        total=total,
        par_page=gestion.PAR_PAGE,
        noms=await gestion.noms_choisis(db, filtres.etablissements, filtres.clubs),
    )


@router.post("/gestes", status_code=status.HTTP_204_NO_CONTENT)
async def agir(entree: GesteEntree, request: Request, acces: SuperAdmin, db: Base) -> None:
    cible = gestion.Cible(entree.utilisateur_id, entree.club_id)
    try:
        await gestion.agir(db, acces, cible, entree.geste, entree.motif, adresse_ip(request))
    except Refus as refus:
        await db.rollback()
        raise HTTPException(refus.statut, str(refus)) from None


@router.get("/a-valider")
async def a_valider(
    _: SuperAdmin,
    db: Base,
    type: Annotated[list[TypeDemande] | None, Query()] = None,
    cause: Annotated[list[CauseDemande] | None, Query()] = None,
    recherche: Recherche = None,
    du: date | None = None,
    au: date | None = None,
    page: Page = 1,
) -> DemandesClassement:
    types = tuple(t for t in (type or TYPES_CLASSEMENT) if t in TYPES_CLASSEMENT)
    filtres = gestion.FiltresDemandes(types, tuple(cause or ()), recherche, du, au, page)
    elements, total = await gestion.a_valider(db, filtres)
    return DemandesClassement(elements=elements, total=total, par_page=gestion.PAR_PAGE)  # type: ignore[arg-type]


@router.post("/a-valider/decision")
async def decider(entree: LotClassementEntree, request: Request, acces: SuperAdmin, db: Base) -> BilanLot:
    """Jusqu'à 50 demandes d'un coup, avec le même motif ; un refus exige un motif."""
    if not entree.valider and not entree.motif:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Écris le motif : il va au journal.")
    demandes = [gestion.ADecider(d.id, d.version) for d in entree.demandes]
    bilan = await gestion.decider_lot(db, acces, demandes, entree.valider, entree.motif, adresse_ip(request))
    return BilanLot(traitees=bilan.traitees, erreurs=bilan.erreurs)  # type: ignore[arg-type]


@router.get("/decisions")
async def decisions(
    _: SuperAdmin,
    db: Base,
    action: Annotated[list[str] | None, Query(max_length=10)] = None,
    recherche: Recherche = None,
    du: date | None = None,
    au: date | None = None,
    page: Page = 1,
) -> DecisionsClassement:
    filtres = gestion.FiltresDecisions(tuple(action or ()), recherche, du, au, page)
    elements, total = await gestion.decisions(db, filtres)
    return DecisionsClassement(elements=elements, total=total, par_page=gestion.PAR_PAGE)  # type: ignore[arg-type]


@router.get("/resume")
async def resume(_: SuperAdmin, db: Base) -> ResumeClassement:
    return ResumeClassement(**await gestion.resume(db))
