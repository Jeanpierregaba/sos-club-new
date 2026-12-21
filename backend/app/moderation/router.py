"""File de modération (spec 023) sous /admin/moderation : lecture, aperçu, quatre décisions, et les actions sur un
contenu retiré du site (spec 074)."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.catalogue import Action
from app.admin.dependances import Acces, adresse_ip, exiger_permission
from app.articles.router import photo_recue
from app.articles.schemas import ChampsArticle, PhotoModification
from app.comptes.inscription import Refus
from app.comptes.models import Role
from app.db import get_session
from app.fichiers import reponse
from app.moderation import decisions, file, photos, photos_equipe, retires
from app.moderation.models import EtatContenu
from app.moderation.schemas import (
    ApercuModeration,
    ApprobationEntree,
    BrouillonEquipeEntree,
    DecisionModerationEntree,
    FileModeration,
    VersionLue,
)
from app.moderation.service import Introuvable

Base = Annotated[AsyncSession, Depends(get_session)]

# Pas de périmètre national exigé : la file est filtrée par la DRE du collaborateur (comme les encadreurs).
Lecteur = Annotated[Acces, Depends(exiger_permission("moderation", Action.consulter))]
Decideur = Annotated[Acces, Depends(exiger_permission("moderation", Action.approuver))]
Depublieur = Annotated[Acces, Depends(exiger_permission("moderation", Action.depublier))]

PROFILS = {
    "eleve": Role.eleve,
    "encadreur": Role.encadreur,
    "collaborateur": Role.admin,
    "visiteur": Role.visiteur,
}

router_admin = APIRouter(prefix="/admin/moderation", tags=["admin"])


@contextmanager
def _traduire() -> Iterator[None]:
    try:
        yield
    except Introuvable:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ce contenu est introuvable.") from None
    except decisions.Interdit:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Tu ne peux pas décider de ton propre contenu.") from None
    except decisions.SansDroitDuType:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Tu n'as pas le droit de décider de ce type de contenu."
        ) from None
    except Refus as refus:
        raise HTTPException(refus.statut, str(refus)) from None


@router_admin.get("")
async def file_moderation(
    db: Base,
    acces: Lecteur,
    etat: EtatContenu = EtatContenu.en_attente,
    type: str | None = None,
    axe: str | None = None,
    dre: str | None = None,
    iesg: UUID | None = None,
    etablissement: UUID | None = None,
    profil: Literal["eleve", "encadreur", "collaborateur", "visiteur"] | None = None,
    club: Annotated[str | None, Query(max_length=100)] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    version: Literal["premiere", "nouvelle"] | None = None,
    photos: Literal["avec", "sans"] | None = None,
    du: date | None = None,
    au: date | None = None,
    automatiques: bool = False,
    ordre: Literal["recent", "ancien"] = "recent",
    page: Annotated[int, Query(ge=1, le=10_000)] = 1,
) -> FileModeration:
    """`automatiques` montre les types publiés d'office (commentaires, partages), que les onglets « à modérer » et « en
    ligne » laissent de côté ; `etat` est alors sans effet."""
    if du and au and du > au:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "La date de début suit la date de fin.")
    filtres = file.Filtres(
        type=type, axe=axe, dre=dre, iesg=iesg, etablissement=etablissement,
        profil=PROFILS[profil] if profil else None, club=club, q=q, version=version, photos=photos, du=du, au=au,
    )  # fmt: skip
    with _traduire():
        return await file.file_attente(db, acces, etat, filtres, automatiques=automatiques, ordre=ordre, page=page)


@router_admin.get("/{contenu_id}")
async def apercu(contenu_id: UUID, db: Base, acces: Lecteur) -> ApercuModeration:
    with _traduire():
        return await decisions.apercu(db, acces, contenu_id)


@router_admin.post("/{contenu_id}/approuver")
async def approuver(
    contenu_id: UUID, entree: ApprobationEntree, request: Request, db: Base, acces: Decideur
) -> ApercuModeration:
    with _traduire():
        await decisions.approuver(
            db, acces, contenu_id, entree.version, adresse_ip(request), doublon_de=entree.doublon_de
        )
        return await decisions.apercu(db, acces, contenu_id)


@router_admin.post("/{contenu_id}/corriger")
async def corriger(
    contenu_id: UUID, entree: DecisionModerationEntree, request: Request, db: Base, acces: Decideur
) -> ApercuModeration:
    with _traduire():
        await decisions.demander_correction(db, acces, contenu_id, entree.version, entree.motif, adresse_ip(request))
        return await decisions.apercu(db, acces, contenu_id)


@router_admin.post("/{contenu_id}/refuser")
async def refuser(
    contenu_id: UUID, entree: DecisionModerationEntree, request: Request, db: Base, acces: Decideur
) -> ApercuModeration:
    with _traduire():
        await decisions.refuser(db, acces, contenu_id, entree.version, entree.motif, adresse_ip(request))
        return await decisions.apercu(db, acces, contenu_id)


@router_admin.post("/{contenu_id}/depublier")
async def depublier(
    contenu_id: UUID, entree: DecisionModerationEntree, request: Request, db: Base, acces: Depublieur
) -> ApercuModeration:
    with _traduire():
        await decisions.depublier(db, acces, contenu_id, entree.version, entree.motif, adresse_ip(request))
        return await decisions.apercu(db, acces, contenu_id)


# Contenus retirés du site (spec 074) ----------------------------------------------------------------------------


@router_admin.put("/{contenu_id}/brouillon")
async def modifier_brouillon(
    contenu_id: UUID, entree: BrouillonEquipeEntree, request: Request, db: Base, acces: Decideur
) -> ApercuModeration:
    champs = ChampsArticle.model_validate(entree.model_dump(exclude={"version"}))
    with _traduire():
        await retires.modifier(db, acces, contenu_id, entree.version, champs, adresse_ip(request))
        return await decisions.apercu(db, acces, contenu_id)


@router_admin.delete("/{contenu_id}/brouillon")
async def abandonner_brouillon(
    contenu_id: UUID, version: int, request: Request, db: Base, acces: Decideur
) -> ApercuModeration:
    with _traduire():
        await retires.abandonner(db, acces, contenu_id, version, adresse_ip(request))
        return await decisions.apercu(db, acces, contenu_id)


@router_admin.post("/{contenu_id}/republier")
async def republier(
    contenu_id: UUID, entree: VersionLue, request: Request, db: Base, acces: Decideur
) -> ApercuModeration:
    with _traduire():
        await retires.republier(db, acces, contenu_id, entree.version, adresse_ip(request))
        return await decisions.apercu(db, acces, contenu_id)


@router_admin.post("/{contenu_id}/renvoyer")
async def renvoyer(
    contenu_id: UUID, entree: DecisionModerationEntree, request: Request, db: Base, acces: Decideur
) -> ApercuModeration:
    with _traduire():
        await retires.renvoyer(db, acces, contenu_id, entree.version, entree.motif, adresse_ip(request))
        return await decisions.apercu(db, acces, contenu_id)


@router_admin.get("/{contenu_id}/photos/{photo_id}/{taille}", response_class=Response)
async def photo(
    contenu_id: UUID, photo_id: UUID, taille: Literal["grande", "vignette"], db: Base, acces: Lecteur
) -> Response:
    with _traduire():
        octets = await photos.lire_pour_moderateur(db, acces, contenu_id, photo_id, taille)
    return reponse.image(octets, publique=False)


# Photos gérées par l'équipe (spec 067) ---------------------------------------------------------------------------


@router_admin.post("/{contenu_id}/photos")
async def ajouter_photo(
    contenu_id: UUID,
    request: Request,
    db: Base,
    acces: Decideur,
    fichier: Annotated[UploadFile, File()],
    version: Annotated[int, Form()],
    attestation: Annotated[bool, Form()] = False,
    legende: Annotated[str | None, Form(max_length=400)] = None,
    couverture: Annotated[bool, Form()] = False,
) -> ApercuModeration:
    octets, legende_propre = await photo_recue(fichier, attestation, legende)
    with _traduire():
        await photos_equipe.ajouter(
            db, acces, contenu_id, version, octets, legende_propre, couverture, adresse_ip(request)
        )
        return await decisions.apercu(db, acces, contenu_id)


@router_admin.post("/{contenu_id}/photos/{photo_id}/remplacer")
async def remplacer_photo(
    contenu_id: UUID,
    photo_id: UUID,
    request: Request,
    db: Base,
    acces: Decideur,
    fichier: Annotated[UploadFile, File()],
    version: Annotated[int, Form()],
    attestation: Annotated[bool, Form()] = False,
    legende: Annotated[str | None, Form(max_length=400)] = None,
) -> ApercuModeration:
    octets, legende_propre = await photo_recue(fichier, attestation, legende)
    with _traduire():
        await photos_equipe.remplacer(
            db, acces, contenu_id, photo_id, version, octets, legende_propre, adresse_ip(request)
        )
        return await decisions.apercu(db, acces, contenu_id)


@router_admin.patch("/{contenu_id}/photos/{photo_id}")
async def modifier_photo(
    contenu_id: UUID, photo_id: UUID, entree: PhotoModification, request: Request, db: Base, acces: Decideur
) -> ApercuModeration:
    with _traduire():
        await photos_equipe.modifier(db, acces, contenu_id, photo_id, entree, adresse_ip(request))
        return await decisions.apercu(db, acces, contenu_id)


@router_admin.delete("/{contenu_id}/photos/{photo_id}")
async def retirer_photo(
    contenu_id: UUID, photo_id: UUID, version: int, request: Request, db: Base, acces: Decideur
) -> ApercuModeration:
    with _traduire():
        await photos_equipe.retirer(db, acces, contenu_id, photo_id, version, adresse_ip(request))
        return await decisions.apercu(db, acces, contenu_id)
