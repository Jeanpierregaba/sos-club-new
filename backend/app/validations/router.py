"""Écran « Demandes » de l'espace administrateur (spec 079) : suppressions de compte et départs d'un club."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.dependances import MESSAGE_DOUBLE_AUTH, Acces, Collaborateur_, adresse_ip, refuser
from app.comptes.inscription import Refus
from app.db import get_session
from app.validations import service
from app.validations.models import TYPES_DEPART, EtatDemande, TypeDemande
from app.validations.schemas import DecisionEntree, DemandeLigne, DemandesComptes, DemandesListe, File

router = APIRouter(prefix="/admin/demandes", tags=["admin"])
Base = Annotated[AsyncSession, Depends(get_session)]

FILES: dict[str, tuple[TypeDemande, ...]] = {
    "suppressions": (TypeDemande.suppression,),
    "departs": TYPES_DEPART,
}


async def _lecteur(request: Request, acces: Collaborateur_, db: Base) -> Acces:
    """Qui peut lire au moins une file : la double authentification est exigée, les deux droits étant sensibles."""
    if acces.double_auth_requise:
        raise HTTPException(status.HTTP_403_FORBIDDEN, MESSAGE_DOUBLE_AUTH)
    if not any(service.peut_consulter(acces, t) for types in FILES.values() for t in types):
        await refuser(db, request, acces, "demandes:consulter")
    return acces


Lecteur = Annotated[Acces, Depends(_lecteur)]


def _ligne(ligne: dict) -> DemandeLigne:
    demande = ligne["DemandeValidation"]
    demandeur = " ".join(p for p in (ligne["demandeur_prenom"], ligne["demandeur_nom"]) if p) or None
    return DemandeLigne(
        id=demande.id,
        type=demande.type,
        etat=demande.etat,
        cause=demande.cause,
        utilisateur_id=demande.utilisateur_id,
        prenom=ligne["prenom"],
        nom=ligne["nom"],
        role=ligne["role"],
        club_nom=ligne["club_nom"],
        dre_code=ligne["dre_code"],
        etablissement_demande=ligne["etablissement_demande"],
        motif=demande.motif,
        par=demande.par,
        demandeur=demandeur,
        cree_le=demande.cree_le,
        en_retard=bool(ligne["en_retard"]),
        decide_le=demande.decide_le,
        motif_decision=demande.motif_decision,
        effet=demande.effet,
        version=demande.version,
    )


@router.get("")
async def lister(
    acces: Lecteur,
    db: Base,
    file: Annotated[File, Query()] = "suppressions",
    etat: Annotated[EtatDemande | None, Query()] = EtatDemande.en_cours,
    recherche: Annotated[str | None, Query(max_length=100)] = None,
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
) -> DemandesListe:
    types = FILES[file]
    lignes, total = await service.lister(db, acces, service.Filtres(types, etat, recherche, page))
    return DemandesListe(
        elements=[_ligne(ligne) for ligne in lignes],
        total=total,
        par_page=service.PAR_PAGE,
        peut_decider=any(service.peut_decider(acces, t) for t in types),
        super_admin=acces.collaborateur.super_admin,
    )


@router.get("/compte")
async def compter(acces: Lecteur, db: Base) -> DemandesComptes:
    return DemandesComptes(**await service.compter(db, acces))


@router.post("/{demande_id}/decision")
async def decider(
    demande_id: UUID, entree: DecisionEntree, request: Request, acces: Lecteur, db: Base
) -> DemandesComptes:
    """Valide ou refuse ; renvoie les demandes qui restent, pour la pastille du menu."""
    try:
        await service.decider(
            db,
            acces,
            demande_id,
            service.Decision(entree.valider, entree.version, entree.motif, entree.sortir_du_classement),
            adresse_ip(request),
        )
    except Refus as refus:
        await db.rollback()
        raise HTTPException(refus.statut, str(refus)) from None
    return DemandesComptes(**await service.compter(db, acces))
