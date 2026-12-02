"""Routes de l'équipe pour ses articles (spec 061), sous /admin/articles. Chaque route exige son droit « Contenus »
au niveau national ; un collaborateur de DRE n'y a pas accès."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Request, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.catalogue import Action
from app.admin.dependances import Acces, adresse_ip, exiger_permission
from app.articles import equipe, service, une
from app.articles.router import Taille, photo_recue, traduire
from app.articles.schemas import (
    ArticleEcriture,
    ArticleEquipe,
    ArticlesEquipe,
    ChoixUne,
    PhotoModification,
    RetraitArticleEntree,
    VersionEntree,
)
from app.db import get_session
from app.fichiers import reponse
from app.moderation import photos
from app.moderation import service as moteur
from app.moderation.models import Contenu, EtatContenu

router_admin = APIRouter(prefix="/admin/articles", tags=["admin"])

Db = Annotated[AsyncSession, Depends(get_session)]


Lecteur = Annotated[Acces, Depends(exiger_permission("contenus", Action.consulter, national=True))]
Createur = Annotated[Acces, Depends(exiger_permission("contenus", Action.creer, national=True))]
Editeur = Annotated[Acces, Depends(exiger_permission("contenus", Action.modifier, national=True))]
Soumetteur = Annotated[Acces, Depends(exiger_permission("contenus", Action.soumettre, national=True))]
Approbateur = Annotated[Acces, Depends(exiger_permission("contenus", Action.approuver, national=True))]
Depublieur = Annotated[Acces, Depends(exiger_permission("contenus", Action.depublier, national=True))]

T = equipe.TYPE


@router_admin.get("")
async def lister(db: Db, acces: Lecteur, etat: EtatContenu | None = None) -> ArticlesEquipe:
    return await equipe.lister(db, etat)


# La une, avant `/{contenu_id}` : « une » n'est pas un identifiant.
@router_admin.put("/une", status_code=status.HTTP_204_NO_CONTENT)
async def choisir_une(entree: ChoixUne, request: Request, db: Db, acces: Approbateur) -> Response:
    with traduire():
        await une.choisir(db, acces, entree.adresse.strip(), adresse_ip(request))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router_admin.delete("/une", status_code=status.HTTP_204_NO_CONTENT)
async def retirer_une(request: Request, db: Db, acces: Approbateur) -> Response:
    await une.retirer_le_choix(db, acces, adresse_ip(request))
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router_admin.post("", status_code=status.HTTP_201_CREATED)
async def creer(entree: ArticleEcriture, request: Request, db: Db, acces: Createur) -> ArticleEquipe:
    with traduire():
        return await equipe.creer(db, acces, entree, adresse_ip(request))


@router_admin.get("/{contenu_id}")
async def lire(contenu_id: UUID, db: Db, acces: Lecteur) -> ArticleEquipe:
    with traduire():
        return await equipe.article(db, await _contenu(db, contenu_id))


@router_admin.patch("/{contenu_id}")
async def modifier(
    contenu_id: UUID, entree: ArticleEcriture, request: Request, db: Db, acces: Editeur
) -> ArticleEquipe:
    with traduire():
        return await equipe.modifier(db, acces, contenu_id, entree, adresse_ip(request))


@router_admin.delete("/{contenu_id}", status_code=status.HTTP_204_NO_CONTENT)
async def supprimer(contenu_id: UUID, db: Db, acces: Editeur) -> Response:
    with traduire():
        await service.supprimer(db, acces.utilisateur, contenu_id, type=T)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router_admin.post("/{contenu_id}/soumettre")
async def soumettre(
    contenu_id: UUID, entree: VersionEntree, request: Request, db: Db, acces: Soumetteur
) -> ArticleEquipe:
    with traduire():
        await service.soumettre(db, acces.utilisateur, contenu_id, entree.version, adresse_ip(request), type=T)
        return await equipe.article(db, await _contenu(db, contenu_id))


@router_admin.post("/{contenu_id}/reprendre")
async def reprendre(contenu_id: UUID, entree: VersionEntree, request: Request, db: Db, acces: Editeur) -> ArticleEquipe:
    with traduire():
        await service.retirer(db, acces.utilisateur, contenu_id, entree.version, adresse_ip(request), type=T)
        return await equipe.article(db, await _contenu(db, contenu_id))


@router_admin.post("/{contenu_id}/publier")
async def publier(
    contenu_id: UUID, entree: VersionEntree, request: Request, db: Db, acces: Approbateur
) -> ArticleEquipe:
    with traduire():
        return await equipe.publier(db, acces, contenu_id, entree.version, adresse_ip(request))


@router_admin.post("/{contenu_id}/retirer")
async def retirer_du_site(
    contenu_id: UUID, entree: RetraitArticleEntree, request: Request, db: Db, acces: Depublieur
) -> ArticleEquipe:
    with traduire():
        return await equipe.retirer_du_site(db, acces, contenu_id, entree.version, entree.motif, adresse_ip(request))


# Photos (spec 024) ------------------------------------------------------------------------------------------------


@router_admin.post("/{contenu_id}/photos")
async def ajouter_photo(
    contenu_id: UUID,
    request: Request,
    db: Db,
    acces: Editeur,
    fichier: Annotated[UploadFile, File()],
    version: Annotated[int, Form()],
    attestation: Annotated[bool, Form()] = False,
    legende: Annotated[str | None, Form(max_length=400)] = None,
    couverture: Annotated[bool, Form()] = False,
) -> ArticleEquipe:
    octets, legende_propre = await photo_recue(fichier, attestation, legende)
    with traduire():
        await service.ajouter_photo(
            db, acces.utilisateur, contenu_id, version, octets, legende_propre, couverture, adresse_ip(request), type=T
        )
        return await equipe.article(db, await _contenu(db, contenu_id))


@router_admin.patch("/{contenu_id}/photos/{photo_id}")
async def modifier_photo(
    contenu_id: UUID, photo_id: UUID, entree: PhotoModification, db: Db, acces: Editeur
) -> ArticleEquipe:
    with traduire():
        await service.modifier_photo(db, acces.utilisateur, contenu_id, photo_id, entree, type=T)
        return await equipe.article(db, await _contenu(db, contenu_id))


@router_admin.delete("/{contenu_id}/photos/{photo_id}")
async def retirer_photo(
    contenu_id: UUID, photo_id: UUID, version: int, request: Request, db: Db, acces: Editeur
) -> ArticleEquipe:
    with traduire():
        await service.retirer_photo(db, acces.utilisateur, contenu_id, photo_id, version, adresse_ip(request), type=T)
        return await equipe.article(db, await _contenu(db, contenu_id))


@router_admin.get("/{contenu_id}/photos/{photo_id}/{taille}", response_class=Response)
async def lire_photo(contenu_id: UUID, photo_id: UUID, taille: Taille, db: Db, acces: Lecteur) -> Response:
    with traduire():
        octets = await photos.lire_pour_auteur(db, acces.utilisateur, contenu_id, T, photo_id, taille)
    return reponse.image(octets, publique=False)


async def _contenu(db: AsyncSession, contenu_id: UUID) -> Contenu:
    contenu = await db.get(Contenu, contenu_id, populate_existing=True)
    if contenu is None or contenu.type != T:
        raise moteur.Introuvable
    return contenu
