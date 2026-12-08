"""Routes des annonces (spec 069) : l'annonce en cours pour le site, et sa gestion dans l'espace admin."""

from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.catalogue import Action
from app.admin.dependances import Acces, adresse_ip, exiger_permission
from app.annonces import service
from app.annonces.schemas import AnnonceAdmin, AnnonceEntree, AnnonceModification, AnnoncePublique, ListeAnnonces
from app.config import settings
from app.db import get_session
from app.fichiers import images

router_public = APIRouter(prefix="/annonces", tags=["annonces"])
router_admin = APIRouter(prefix="/admin/annonces", tags=["admin"])

Db = Annotated[AsyncSession, Depends(get_session)]
Lecteur = Annotated[Acces, Depends(exiger_permission("annonces", Action.consulter, national=True))]
Createur = Annotated[Acces, Depends(exiger_permission("annonces", Action.creer, national=True))]
Redacteur = Annotated[Acces, Depends(exiger_permission("annonces", Action.modifier, national=True))]
Fichier = Annotated[UploadFile, File()]


def _http(refus: service.Refus) -> HTTPException:
    return HTTPException(refus.statut, refus.message)


async def _image(fichier: UploadFile) -> images.ImagesPreparees:
    # Starlette a déjà reçu le formulaire : on n'en lit que la limite + 1 octet pour décider.
    limite = settings.photo_octets_max
    octets = await fichier.read(limite + 1)
    if len(octets) > limite:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"Cette image dépasse {limite // (1024 * 1024)} Mo : réduis la taille du fichier avant de l'envoyer.",
        )
    try:
        return await images.preparer(octets)
    except images.ImageRefusee as refus:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(refus)) from None


# Public -----------------------------------------------------------------------------------------------------------


@router_public.get("/en-cours")
async def en_cours(db: Db) -> AnnoncePublique | None:
    return await service.en_cours(db)


@router_public.get("/{annonce_id}/image/{taille}", response_class=Response)
async def image_publique(annonce_id: UUID, taille: str, db: Db) -> Response:
    return await service.image_publique(db, annonce_id, taille)


# Admin ------------------------------------------------------------------------------------------------------------


@router_admin.get("")
async def lister(db: Db, _: Lecteur) -> ListeAnnonces:
    return ListeAnnonces(annonces=await service.lister(db))


@router_admin.post("", status_code=status.HTTP_201_CREATED)
async def creer(
    request: Request,
    db: Db,
    acces: Createur,
    fichier: Fichier,
    titre: Annotated[str, Form()],
    texte_alternatif: Annotated[str, Form()],
    debut: Annotated[datetime, Form()],
    fin: Annotated[datetime, Form()],
    lien: Annotated[str | None, Form()] = None,
) -> AnnonceAdmin:
    try:
        entree = AnnonceEntree(titre=titre, texte_alternatif=texte_alternatif, lien=lien, debut=debut, fin=fin)
    except ValidationError as erreur:
        raise RequestValidationError(erreur.errors()) from None
    preparees = await _image(fichier)
    try:
        return await service.creer(db, acces, entree, preparees, adresse_ip(request))
    except service.Refus as refus:
        raise _http(refus) from None


@router_admin.put("/{annonce_id}")
async def modifier(
    annonce_id: UUID, entree: AnnonceModification, request: Request, db: Db, acces: Redacteur
) -> AnnonceAdmin:
    try:
        return await service.modifier(db, acces, annonce_id, entree, adresse_ip(request))
    except service.Refus as refus:
        raise _http(refus) from None


@router_admin.put("/{annonce_id}/image")
async def remplacer_image(
    annonce_id: UUID, request: Request, db: Db, acces: Redacteur, fichier: Fichier, version: Annotated[int, Form()]
) -> AnnonceAdmin:
    preparees = await _image(fichier)
    try:
        return await service.remplacer_image(db, acces, annonce_id, version, preparees, adresse_ip(request))
    except service.Refus as refus:
        raise _http(refus) from None


@router_admin.post("/{annonce_id}/arreter")
async def arreter(annonce_id: UUID, version: int, request: Request, db: Db, acces: Redacteur) -> AnnonceAdmin:
    try:
        return await service.arreter(db, acces, annonce_id, version, adresse_ip(request))
    except service.Refus as refus:
        raise _http(refus) from None


@router_admin.delete("/{annonce_id}", status_code=status.HTTP_204_NO_CONTENT)
async def supprimer(annonce_id: UUID, version: int, request: Request, db: Db, acces: Redacteur) -> None:
    try:
        await service.supprimer(db, acces, annonce_id, version, adresse_ip(request))
    except service.Refus as refus:
        raise _http(refus) from None


@router_admin.get("/{annonce_id}/image/{taille}", response_class=Response)
async def image_admin(annonce_id: UUID, taille: str, db: Db, _: Lecteur) -> Response:
    try:
        annonce = await service.charger(db, annonce_id)
    except service.Refus as refus:
        raise _http(refus) from None
    return await service.image(annonce, taille)
