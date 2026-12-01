"""Routes de l'équipe pour les forums (spec 058). Les forums publics et leurs messages se décident dans la file de
modération ; ici, l'équipe lit, traite les signalements et modère les forums privés."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.catalogue import Action
from app.admin.dependances import Acces, adresse_ip, exiger_permission
from app.db import get_session
from app.forums import administration
from app.forums.models import EtatForum, VisibiliteForum
from app.forums.router import sans_cache, traduire
from app.forums.schemas import (
    ExclusionEquipeEntree,
    ForumAdminDetail,
    MotifEntree,
    PageForumsAdmin,
    PageMessagesAdmin,
    RetraitEquipeEntree,
    SignalementForumAdmin,
)

router_admin = APIRouter(prefix="/admin/forums", tags=["admin"], dependencies=[Depends(sans_cache)])

Db = Annotated[AsyncSession, Depends(get_session)]
Lecteur = Annotated[Acces, Depends(exiger_permission("forums", Action.consulter))]
Moderateur = Annotated[Acces, Depends(exiger_permission("forums", Action.modifier))]
Page = Annotated[int, Query(ge=1, le=10_000)]


@router_admin.get("")
async def lister(
    db: Db,
    acces: Lecteur,
    visibilite: VisibiliteForum | None = None,
    recherche: Annotated[str | None, Query(max_length=100)] = None,
    page: Page = 1,
) -> PageForumsAdmin:
    return await administration.lister(db, acces, visibilite=visibilite, recherche=recherche, page=page)


@router_admin.get("/signalements")
async def signalements(request: Request, db: Db, acces: Lecteur) -> list[SignalementForumAdmin]:
    return await administration.signalements(db, acces, adresse_ip(request))


@router_admin.get("/{forum_id}")
async def detail(forum_id: UUID, request: Request, db: Db, acces: Lecteur) -> ForumAdminDetail:
    with traduire():
        return await administration.detail(db, acces, forum_id, adresse_ip(request))


@router_admin.get("/{forum_id}/messages")
async def messages(forum_id: UUID, request: Request, db: Db, acces: Lecteur, page: Page = 1) -> PageMessagesAdmin:
    with traduire():
        return await administration.messages(db, acces, forum_id, page, adresse_ip(request))


@router_admin.post("/messages/{message_id}/retirer", status_code=status.HTTP_204_NO_CONTENT)
async def retirer_message(
    message_id: UUID, entree: RetraitEquipeEntree, request: Request, db: Db, acces: Moderateur
) -> None:
    with traduire():
        await administration.retirer_message(db, acces, message_id, entree, adresse_ip(request))


@router_admin.post("/messages/{message_id}/classer", status_code=status.HTTP_204_NO_CONTENT)
async def classer(message_id: UUID, request: Request, db: Db, acces: Moderateur) -> None:
    with traduire():
        await administration.classer(db, acces, message_id, adresse_ip(request))


@router_admin.post("/{forum_id}/clore")
async def clore(forum_id: UUID, entree: MotifEntree, request: Request, db: Db, acces: Moderateur) -> ForumAdminDetail:
    with traduire():
        return await administration.changer_etat(db, acces, forum_id, EtatForum.clos, entree.motif, adresse_ip(request))


@router_admin.post("/{forum_id}/retirer")
async def retirer(forum_id: UUID, entree: MotifEntree, request: Request, db: Db, acces: Moderateur) -> ForumAdminDetail:
    with traduire():
        return await administration.changer_etat(
            db, acces, forum_id, EtatForum.retire, entree.motif, adresse_ip(request)
        )


@router_admin.post("/{forum_id}/rouvrir")
async def rouvrir(forum_id: UUID, request: Request, db: Db, acces: Moderateur) -> ForumAdminDetail:
    with traduire():
        return await administration.changer_etat(db, acces, forum_id, EtatForum.ouvert, None, adresse_ip(request))


@router_admin.post("/{forum_id}/exclusions", status_code=status.HTTP_204_NO_CONTENT)
async def exclure(forum_id: UUID, entree: ExclusionEquipeEntree, request: Request, db: Db, acces: Moderateur) -> None:
    with traduire():
        await administration.exclure(db, acces, forum_id, entree.message_id, entree.motif, adresse_ip(request))


@router_admin.delete("/{forum_id}/exclusions/{exclusion_id}", status_code=status.HTTP_204_NO_CONTENT)
async def readmettre(forum_id: UUID, exclusion_id: UUID, request: Request, db: Db, acces: Moderateur) -> None:
    with traduire():
        await administration.readmettre(db, acces, forum_id, exclusion_id, adresse_ip(request))
