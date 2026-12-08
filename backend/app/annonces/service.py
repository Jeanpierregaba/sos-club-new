"""Gestion des annonces (spec 069, ADR-0021). Les droits « annonces » sont vérifiés par les routes.

Une annonce se publie sans relecture : elle s'affiche dès son début et jusqu'à sa fin. Si plusieurs périodes se
chevauchent, seule celle qui a commencé le plus récemment s'affiche.

Fichiers (ADR-0010) : l'image est préparée avant le verrou (c'est long). La nouvelle image est écrite avant la
validation de la base et effacée aussitôt si elle échoue ; l'ancienne n'est effacée qu'après la validation qui la
libère. Les fonctions qui touchent aux fichiers valident donc elles-mêmes la transaction.
"""

import logging
from collections.abc import Iterable
from datetime import UTC, datetime
from uuid import UUID, uuid7

from fastapi import HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.dependances import Acces
from app.admin.journal import journaliser
from app.annonces.models import Annonce
from app.annonces.schemas import AnnonceAdmin, AnnonceEntree, AnnonceModification, AnnoncePublique, EtatAnnonce
from app.fichiers.images import ImagesPreparees
from app.fichiers.stockage import StockageIndisponible, stockage

logger = logging.getLogger(__name__)

INTROUVABLE = "Cette annonce est introuvable."
INDISPONIBLE = "L'enregistrement des images est indisponible pour le moment : réessaie plus tard."
CHANGEE = "Cette annonce a changé depuis que tu l'as ouverte : recharge la page."
TAILLES = ("grande", "vignette")


class Refus(Exception):
    def __init__(self, message: str, statut: int) -> None:
        super().__init__(message)
        self.message = message
        self.statut = statut


def _maintenant() -> datetime:
    return datetime.now(UTC)


# Lecture ----------------------------------------------------------------------------------------------------------


def etat(annonce: Annonce, maintenant: datetime | None = None) -> EtatAnnonce:
    maintenant = maintenant or _maintenant()
    if maintenant < annonce.debut:
        return "programmee"
    return "en_cours" if maintenant < annonce.fin else "terminee"


def vue(annonce: Annonce) -> AnnonceAdmin:
    base = f"/api/admin/annonces/{annonce.id}/image"
    return AnnonceAdmin(
        id=annonce.id,
        titre=annonce.titre,
        texte_alternatif=annonce.texte_alternatif,
        lien=annonce.lien,
        debut=annonce.debut,
        fin=annonce.fin,
        etat=etat(annonce),
        image=f"{base}/grande?v={annonce.version}",
        vignette=f"{base}/vignette?v={annonce.version}",
        version=annonce.version,
        cree_le=annonce.cree_le,
        modifie_le=annonce.modifie_le,
    )


async def lister(db: AsyncSession) -> list[AnnonceAdmin]:
    toutes = (await db.scalars(select(Annonce).order_by(Annonce.debut.desc(), Annonce.id.desc()))).all()
    return [vue(a) for a in toutes]


async def charger(db: AsyncSession, annonce_id: UUID) -> Annonce:
    annonce = await db.get(Annonce, annonce_id, populate_existing=True)
    if annonce is None:
        raise Refus(INTROUVABLE, status.HTTP_404_NOT_FOUND)
    return annonce


async def _en_cours(db: AsyncSession) -> Annonce | None:
    maintenant = _maintenant()
    return await db.scalar(
        select(Annonce)
        .where(Annonce.debut <= maintenant, Annonce.fin > maintenant)
        .order_by(Annonce.debut.desc(), Annonce.cree_le.desc(), Annonce.id.desc())
        .limit(1)
    )


async def en_cours(db: AsyncSession) -> AnnoncePublique | None:
    annonce = await _en_cours(db)
    if annonce is None:
        return None
    return AnnoncePublique(
        id=annonce.id,
        image=f"/api/annonces/{annonce.id}/image/grande?v={annonce.version}",
        texte_alternatif=annonce.texte_alternatif,
        lien=annonce.lien,
        version=annonce.version,
    )


async def image_publique(db: AsyncSession, annonce_id: UUID, taille: str) -> Response:
    """Seule l'annonce qui s'affiche sert son image au public : programmée, terminée ou éclipsée, rien."""
    annonce = await _en_cours(db)
    if annonce is None or annonce.id != annonce_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, INTROUVABLE)
    return await image(annonce, taille)


async def image(annonce: Annonce, taille: str) -> Response:
    if taille not in TAILLES:
        raise HTTPException(status.HTTP_404_NOT_FOUND, INTROUVABLE)
    cle = annonce.image_grande if taille == "grande" else annonce.image_vignette
    try:
        octets = await stockage().lire(cle)
    except StockageIndisponible:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, INDISPONIBLE) from None
    if octets is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, INTROUVABLE)
    return Response(
        content=octets,
        media_type="image/webp",
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )


# Écriture ---------------------------------------------------------------------------------------------------------


def _valider(entree: AnnonceEntree) -> None:
    if entree.fin <= entree.debut:
        raise Refus("La fin de l'annonce doit venir après son début.", status.HTTP_422_UNPROCESSABLE_CONTENT)
    lien = entree.lien or None
    # Un navigateur lit « \\ » comme « / » : « /\\site » mènerait ailleurs, comme « //site ».
    if lien is not None and (
        any(c.isspace() for c in lien)
        or "\\" in lien
        or not (lien.startswith("https://") or (lien.startswith("/") and not lien.startswith("//")))
    ):
        raise Refus(
            "Le lien doit être une page du site (qui commence par « / ») ou une adresse en « https:// ».",
            status.HTTP_422_UNPROCESSABLE_CONTENT,
        )
    entree.lien = lien


def _journal(db: AsyncSession, action: str, acces: Acces, annonce: Annonce, ip: str, **details: object) -> None:
    journaliser(
        db, action, acces.utilisateur, cible_type="annonce", cible_id=annonce.id,
        details={"titre": annonce.titre, **details}, adresse_ip=ip,
    )  # fmt: skip


def _cles() -> tuple[str, str]:
    """Des clés neuves à chaque image : une image remplacée n'a plus aucune adresse."""
    tirage = uuid7()
    return f"annonces/{tirage}-grande.webp", f"annonces/{tirage}-vignette.webp"


async def _ecrire(fichiers: dict[str, bytes]) -> None:
    disque = stockage()
    try:
        for cle, octets in fichiers.items():
            await disque.enregistrer(cle, octets)
    except StockageIndisponible:
        await _effacer(fichiers)
        raise Refus(INDISPONIBLE, status.HTTP_503_SERVICE_UNAVAILABLE) from None
    except BaseException:
        # Requête annulée entre deux écritures : pas de fichier orphelin.
        await _effacer(fichiers)
        raise


async def _effacer(cles: Iterable[str]) -> None:
    """Appelée hors transaction : un fichier qui résiste est journalisé, l'opération reste réussie."""
    disque = stockage()
    for cle in cles:
        try:
            await disque.supprimer(cle)
        except OSError, StockageIndisponible:
            logger.warning("Image d'annonce non effacée : %s", cle)


async def _verrouiller(db: AsyncSession, annonce_id: UUID, version: int) -> Annonce:
    annonce = await db.scalar(
        select(Annonce).where(Annonce.id == annonce_id).with_for_update().execution_options(populate_existing=True)
    )
    if annonce is None:
        raise Refus(INTROUVABLE, status.HTTP_404_NOT_FOUND)
    if annonce.version != version:
        raise Refus(CHANGEE, status.HTTP_409_CONFLICT)
    return annonce


async def creer(
    db: AsyncSession, acces: Acces, entree: AnnonceEntree, preparees: ImagesPreparees, ip: str
) -> AnnonceAdmin:
    _valider(entree)
    identifiant = uuid7()
    grande, vignette = _cles()
    fichiers = {grande: preparees.grande.octets, vignette: preparees.vignette.octets}
    await _ecrire(fichiers)
    annonce = Annonce(
        id=identifiant,
        titre=entree.titre,
        texte_alternatif=entree.texte_alternatif,
        lien=entree.lien,
        debut=entree.debut,
        fin=entree.fin,
        image_grande=grande,
        image_vignette=vignette,
        cree_par=acces.utilisateur.id,
    )
    try:
        db.add(annonce)
        await db.flush()
        _journal(db, "annonce_creee", acces, annonce, ip)
        await db.commit()
    except BaseException:
        await db.rollback()
        await _effacer(fichiers)
        raise
    return vue(await charger(db, identifiant))


async def modifier(
    db: AsyncSession, acces: Acces, annonce_id: UUID, entree: AnnonceModification, ip: str
) -> AnnonceAdmin:
    _valider(entree)
    annonce = await _verrouiller(db, annonce_id, entree.version)
    changes = [
        champ
        for champ in ("titre", "texte_alternatif", "lien", "debut", "fin")
        if getattr(annonce, champ) != getattr(entree, champ)
    ]
    for champ in changes:
        setattr(annonce, champ, getattr(entree, champ))
    if changes:
        _journal(db, "annonce_modifiee", acces, annonce, ip, champs=changes)
    await db.commit()
    return vue(await charger(db, annonce_id))


async def remplacer_image(
    db: AsyncSession, acces: Acces, annonce_id: UUID, version: int, preparees: ImagesPreparees, ip: str
) -> AnnonceAdmin:
    grande, vignette = _cles()
    fichiers = {grande: preparees.grande.octets, vignette: preparees.vignette.octets}
    await _ecrire(fichiers)
    try:
        annonce = await _verrouiller(db, annonce_id, version)
        anciennes = [annonce.image_grande, annonce.image_vignette]
        annonce.image_grande, annonce.image_vignette = grande, vignette
        _journal(db, "annonce_image_remplacee", acces, annonce, ip)
        await db.commit()
    except BaseException:
        await db.rollback()
        await _effacer(fichiers)
        raise
    await _effacer(anciennes)
    return vue(await charger(db, annonce_id))


async def arreter(db: AsyncSession, acces: Acces, annonce_id: UUID, version: int, ip: str) -> AnnonceAdmin:
    """Met la fin à maintenant : l'annonce en cours quitte aussitôt le site. Une annonce programmée garde ses dates :
    on la modifie ou on la supprime."""
    annonce = await _verrouiller(db, annonce_id, version)
    maintenant = _maintenant()
    if annonce.fin <= maintenant:
        raise Refus("Cette annonce est déjà terminée.", status.HTTP_409_CONFLICT)
    if annonce.debut >= maintenant:
        raise Refus(
            "Cette annonce n'a pas encore commencé : change ses dates ou supprime-la.", status.HTTP_409_CONFLICT
        )
    annonce.fin = maintenant
    _journal(db, "annonce_arretee", acces, annonce, ip)
    await db.commit()
    return vue(await charger(db, annonce_id))


async def supprimer(db: AsyncSession, acces: Acces, annonce_id: UUID, version: int, ip: str) -> None:
    annonce = await _verrouiller(db, annonce_id, version)
    cles = [annonce.image_grande, annonce.image_vignette]
    _journal(db, "annonce_supprimee", acces, annonce, ip)
    await db.delete(annonce)
    await db.commit()
    await _effacer(cles)
