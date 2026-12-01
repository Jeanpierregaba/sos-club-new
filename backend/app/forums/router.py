"""Routes des forums (spec 058). Public : /forums. Privé du club : /clubs/moi/forums. Encadreurs : /mes-forums."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

import app.forums.types  # noqa: F401  (déclare les types « forum » et « message_forum » au moteur de modération)
from app.admin.dependances import adresse_ip
from app.comptes.dependances import utilisateur_courant, utilisateur_facultatif
from app.comptes.inscription import Refus
from app.comptes.models import Utilisateur
from app.db import get_session
from app.forums import acces, animation, messages_prives, messages_publics, service
from app.forums.models import EtatForum
from app.forums.schemas import (
    AnimationForum,
    CreationForum,
    ExclusionEntree,
    ForumAnime,
    ForumDetail,
    MesForums,
    MessageEntree,
    MessageForum,
    MessagePublicAuteur,
    ModificationForum,
    MotifEntree,
    PageForums,
    PageMessages,
    RetraitEntree,
    VersionEntree,
)
from app.moderation.service import Introuvable

Base = Annotated[AsyncSession, Depends(get_session)]
Connecte = Annotated[Utilisateur, Depends(utilisateur_courant)]
Facultatif = Annotated[Utilisateur | None, Depends(utilisateur_facultatif)]
Page = Annotated[int, Query(ge=1, le=10_000)]


def sans_cache(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


router_public = APIRouter(prefix="/forums", tags=["forums"])
router_club = APIRouter(prefix="/clubs/moi/forums", tags=["forums"], dependencies=[Depends(sans_cache)])
router_animation = APIRouter(prefix="/mes-forums", tags=["forums"], dependencies=[Depends(sans_cache)])


@contextmanager
def traduire() -> Iterator[None]:
    try:
        yield
    except Introuvable:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ce forum ou ce message est introuvable.") from None
    except Refus as refus:
        raise HTTPException(refus.statut, str(refus)) from None


# Public ----------------------------------------------------------------------------------------------------------


@router_public.get("")
async def forums_publics(
    db: Base, axe: Annotated[str | None, Query(max_length=40)] = None, page: Page = 1
) -> PageForums:
    return await service.forums_publics(db, axe, page)


@router_public.get("/{forum_id}")
async def forum_public(forum_id: UUID, db: Base, utilisateur: Facultatif) -> ForumDetail:
    with traduire():
        forum, droits = await acces.forum_public(db, utilisateur, forum_id)
        return await service.detail(db, forum, droits)


@router_public.get("/{forum_id}/messages")
async def messages_publics_du_forum(forum_id: UUID, db: Base, utilisateur: Facultatif, page: Page = 1) -> PageMessages:
    with traduire():
        return await messages_publics.lister(db, utilisateur, forum_id, page)


@router_public.get("/{forum_id}/mes-messages", dependencies=[Depends(sans_cache)])
async def mes_messages(forum_id: UUID, db: Base, utilisateur: Connecte) -> list[MessagePublicAuteur]:
    with traduire():
        return await messages_publics.mes_messages(db, utilisateur, forum_id)


@router_public.post(
    "/{forum_id}/messages",
    status_code=status.HTTP_201_CREATED,
    responses={200: {"description": "Double envoi : le message déjà enregistré."}},
)
async def ecrire_en_public(
    forum_id: UUID, entree: MessageEntree, request: Request, response: Response, db: Base, utilisateur: Connecte
) -> MessagePublicAuteur:
    with traduire():
        message, cree = await messages_publics.envoyer(db, utilisateur, forum_id, entree, adresse_ip(request))
    if not cree:
        response.status_code = status.HTTP_200_OK
    return message


@router_public.delete("/messages/{message_id}", status_code=status.HTTP_204_NO_CONTENT)
async def retirer_mon_message_public(message_id: UUID, request: Request, db: Base, utilisateur: Connecte) -> None:
    with traduire():
        await messages_publics.retirer(db, utilisateur, message_id, adresse_ip(request))


@router_public.post("/messages/{message_id}/signalement", status_code=status.HTTP_204_NO_CONTENT)
async def signaler_un_message_public(message_id: UUID, entree: MotifEntree, db: Base, utilisateur: Connecte) -> None:
    with traduire():
        await animation.signaler_public(db, utilisateur, message_id, entree.motif)


# Privé ------------------------------------------------------------------------------------------------------------


@router_club.get("")
async def forums_du_club(db: Base, utilisateur: Connecte, page: Page = 1) -> PageForums:
    with traduire():
        return await service.forums_du_club(db, utilisateur, page)


@router_club.get("/{forum_id}")
async def forum_prive(forum_id: UUID, db: Base, utilisateur: Connecte) -> ForumDetail:
    with traduire():
        forum, droits = await acces.forum_prive(db, utilisateur, forum_id)
        return await service.detail(db, forum, droits)


@router_club.get("/{forum_id}/messages")
async def messages_du_forum(forum_id: UUID, db: Base, utilisateur: Connecte, page: Page = 1) -> PageMessages:
    with traduire():
        return await messages_prives.lister(db, utilisateur, forum_id, page)


@router_club.post(
    "/{forum_id}/messages",
    status_code=status.HTTP_201_CREATED,
    responses={200: {"description": "Double envoi : le message déjà enregistré."}},
)
async def ecrire_en_prive(
    forum_id: UUID, entree: MessageEntree, response: Response, db: Base, utilisateur: Connecte
) -> MessageForum:
    with traduire():
        message, cree = await messages_prives.envoyer(db, utilisateur, forum_id, entree)
    if not cree:
        response.status_code = status.HTTP_200_OK
    return message


@router_club.delete("/messages/{message_id}", status_code=status.HTTP_204_NO_CONTENT)
async def retirer_mon_message(message_id: UUID, db: Base, utilisateur: Connecte) -> None:
    with traduire():
        await messages_prives.retirer(db, utilisateur, message_id)


@router_club.post("/messages/{message_id}/signalement", status_code=status.HTTP_204_NO_CONTENT)
async def signaler_un_message(message_id: UUID, entree: MotifEntree, db: Base, utilisateur: Connecte) -> None:
    with traduire():
        await animation.signaler_prive(db, utilisateur, message_id, entree.motif)


# Encadreurs -------------------------------------------------------------------------------------------------------


@router_animation.get("")
async def mes_forums(db: Base, utilisateur: Connecte) -> MesForums:
    with traduire():
        return await service.mes_forums(db, utilisateur)


@router_animation.post("", status_code=status.HTTP_201_CREATED)
async def creer(entree: CreationForum, request: Request, db: Base, utilisateur: Connecte) -> ForumAnime:
    with traduire():
        return await service.creer(db, utilisateur, entree, adresse_ip(request))


@router_animation.get("/{forum_id}")
async def forum_anime(forum_id: UUID, db: Base, utilisateur: Connecte) -> ForumAnime:
    with traduire():
        return await service.anime(db, utilisateur, forum_id)


@router_animation.put("/{forum_id}")
async def modifier(
    forum_id: UUID, entree: ModificationForum, request: Request, db: Base, utilisateur: Connecte
) -> ForumAnime:
    with traduire():
        return await service.modifier(db, utilisateur, forum_id, entree, adresse_ip(request))


@router_animation.post("/{forum_id}/soumettre")
async def soumettre(
    forum_id: UUID, entree: VersionEntree, request: Request, db: Base, utilisateur: Connecte
) -> ForumAnime:
    with traduire():
        return await service.soumettre(db, utilisateur, forum_id, entree.version, adresse_ip(request))


@router_animation.post("/{forum_id}/reprendre")
async def reprendre(
    forum_id: UUID, entree: VersionEntree, request: Request, db: Base, utilisateur: Connecte
) -> ForumAnime:
    with traduire():
        return await service.reprendre(db, utilisateur, forum_id, entree.version, adresse_ip(request))


@router_animation.delete("/{forum_id}", status_code=status.HTTP_204_NO_CONTENT)
async def supprimer(forum_id: UUID, db: Base, utilisateur: Connecte, version: Annotated[int, Query(ge=1)]) -> None:
    with traduire():
        await service.supprimer(db, utilisateur, forum_id, version)


@router_animation.post("/{forum_id}/clore")
async def clore(forum_id: UUID, request: Request, db: Base, utilisateur: Connecte) -> ForumAnime:
    with traduire():
        return await service.changer_etat(db, utilisateur, forum_id, EtatForum.clos, adresse_ip(request))


@router_animation.post("/{forum_id}/rouvrir")
async def rouvrir(forum_id: UUID, request: Request, db: Base, utilisateur: Connecte) -> ForumAnime:
    with traduire():
        return await service.changer_etat(db, utilisateur, forum_id, EtatForum.ouvert, adresse_ip(request))


@router_animation.get("/{forum_id}/animation")
async def tableau(forum_id: UUID, db: Base, utilisateur: Connecte) -> AnimationForum:
    with traduire():
        return await animation.tableau(db, utilisateur, forum_id)


@router_animation.post("/messages/{message_id}/retirer", status_code=status.HTTP_204_NO_CONTENT)
async def retirer_un_message(
    message_id: UUID, entree: RetraitEntree, request: Request, db: Base, utilisateur: Connecte
) -> None:
    with traduire():
        await animation.retirer(db, utilisateur, message_id, entree, adresse_ip(request))


@router_animation.post("/messages/{message_id}/retablir", status_code=status.HTTP_204_NO_CONTENT)
async def retablir_un_message(message_id: UUID, request: Request, db: Base, utilisateur: Connecte) -> None:
    with traduire():
        await animation.retablir(db, utilisateur, message_id, adresse_ip(request))


@router_animation.post("/{forum_id}/exclusions", status_code=status.HTTP_204_NO_CONTENT)
async def exclure(forum_id: UUID, entree: ExclusionEntree, request: Request, db: Base, utilisateur: Connecte) -> None:
    with traduire():
        await animation.exclure(db, utilisateur, forum_id, entree.message_id, entree.motif, adresse_ip(request))


@router_animation.delete("/{forum_id}/exclusions/{exclusion_id}", status_code=status.HTTP_204_NO_CONTENT)
async def readmettre(forum_id: UUID, exclusion_id: UUID, request: Request, db: Base, utilisateur: Connecte) -> None:
    with traduire():
        await animation.readmettre(db, utilisateur, forum_id, exclusion_id, adresse_ip(request))
