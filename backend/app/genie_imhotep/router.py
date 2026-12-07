"""Routes du championnat Génie Imhotep (spec 068) : l'encadrant rattaché, et le public."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.dependances import adresse_ip
from app.comptes.dependances import utilisateur_courant
from app.comptes.inscription import Refus
from app.comptes.models import Utilisateur
from app.db import get_session
from app.genie_imhotep import inscriptions, public
from app.genie_imhotep.schemas import (
    EditionGeniePublic,
    EditionsGeniePublic,
    EnvoiGenieEntree,
    FicheGenieEntree,
    VueGenieClub,
)

Base = Annotated[AsyncSession, Depends(get_session)]
Connecte = Annotated[Utilisateur, Depends(utilisateur_courant)]

router_club = APIRouter(prefix="/mon-club/genie-imhotep", tags=["genie-imhotep"])
router_public = APIRouter(prefix="/genie-imhotep", tags=["genie-imhotep"])


@contextmanager
def traduire_refus() -> Iterator[None]:
    try:
        yield
    except Refus as refus:
        raise HTTPException(refus.statut, str(refus)) from None


@router_club.get("")
async def fiche_du_club(utilisateur: Connecte, db: Base) -> VueGenieClub:
    with traduire_refus():
        return await inscriptions.vue(db, utilisateur)


@router_club.put("")
async def enregistrer(entree: FicheGenieEntree, request: Request, utilisateur: Connecte, db: Base) -> VueGenieClub:
    with traduire_refus():
        return await inscriptions.enregistrer(db, utilisateur, entree, adresse_ip(request))


@router_club.post("/envoyer")
async def envoyer(entree: EnvoiGenieEntree, request: Request, utilisateur: Connecte, db: Base) -> VueGenieClub:
    with traduire_refus():
        return await inscriptions.envoyer(db, utilisateur, entree, adresse_ip(request))


@router_public.get("/editions")
async def editions_publiques(db: Base) -> EditionsGeniePublic:
    return await public.liste(db)


@router_public.get("/editions/{annee_scolaire}")
async def edition_publique(annee_scolaire: str, db: Base) -> EditionGeniePublic:
    with traduire_refus():
        return await public.detail(db, annee_scolaire)
