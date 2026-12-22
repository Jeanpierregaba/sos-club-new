"""Côté auteur du moteur de modération (ADR-0009) : créer, modifier, soumettre, retirer, supprimer.

Chaque opération verrouille l'en-tête (`FOR UPDATE`) et contrôle sa version : l'auteur et un modérateur qui
agissent en même temps ne s'écrasent jamais. Une version soumise ne change plus ; pour un contenu publié, une
modification ouvre une nouvelle version, et l'ancienne reste en ligne jusqu'à la décision.
"""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid7

from sqlalchemy import ColumnElement, Uuid, and_, func, insert, literal, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.admin.journal import journaliser
from app.comptes.inscription import Refus
from app.comptes.models import Role, Utilisateur
from app.eleves.models import Eleve
from app.encadreurs.models import Encadreur
from app.moderation.models import (
    Contenu,
    DecisionModeration,
    EtatContenu,
    EtatVersion,
    Photo,
    TypeDecision,
    VersionContenu,
    VersionPhoto,
)
from app.moderation.types import type_de
from app.referentiel.models import Etablissement, Iesg

MAX_BROUILLONS = 20
MESSAGE_VERSION = "Ce contenu a été modifié entre-temps : recharge la page."


class Introuvable(Exception):
    pass


# Ce que l'auteur peut faire, selon l'état de l'en-tête.
MODIFIABLES = {EtatContenu.brouillon, EtatContenu.a_corriger, EtatContenu.publie, EtatContenu.depublie}
SOUMETTABLES = {EtatContenu.brouillon, EtatContenu.a_corriger}


async def contenu_de(
    db: AsyncSession, auteur: Utilisateur, contenu_id: UUID, type: str, *, verrouiller: bool = False
) -> Contenu:
    """Le contenu de cet auteur, sinon Introuvable : un contenu d'un autre répond comme s'il n'existait pas. Un
    contenu collectif (un article de l'équipe, spec 061) appartient à l'équipe : la route a déjà vérifié le droit."""
    contenu = await db.get(Contenu, contenu_id, with_for_update=verrouiller, populate_existing=verrouiller)
    if contenu is None or contenu.type != type:
        raise Introuvable
    if contenu.auteur_id != auteur.id and not type_de(type).collectif:
        raise Introuvable
    return contenu


def verifier_version(contenu: Contenu, version: int | None) -> None:
    if version is None or contenu.version != version:
        raise Refus(MESSAGE_VERSION, 409)


async def version(db: AsyncSession, version_id: UUID | None) -> VersionContenu | None:
    return await db.get(VersionContenu, version_id) if version_id else None


async def version_visible_auteur(db: AsyncSession, contenu: Contenu) -> VersionContenu:
    """La version de travail si elle existe, sinon celle en ligne, sinon (contenu dépublié) la dernière, sans le
    brouillon de l'équipe (spec 074), que l'auteur ne voit jamais."""
    courante = await version(db, contenu.version_travail_id or contenu.version_publiee_id)
    if courante is None:
        courante = await db.scalar(
            select(VersionContenu)
            .where(VersionContenu.contenu_id == contenu.id, ~ecartee_de_l_auteur())
            .order_by(VersionContenu.numero.desc())
            .limit(1)
        )
    assert courante is not None
    return courante


def brouillon_equipe() -> ColumnElement[bool]:
    """Le brouillon de l'équipe sur un contenu retiré (spec 074) : une version de travail ouverte par un modérateur."""
    return and_(VersionContenu.par_equipe, VersionContenu.etat == EtatVersion.travail)


def ecartee_de_l_auteur() -> ColumnElement[bool]:
    """Un brouillon de l'équipe, en cours ou abandonné : jamais la « dernière version » de l'auteur. Republié ou
    renvoyé pour correction, il en devient une."""
    return and_(VersionContenu.par_equipe, VersionContenu.etat.in_([EtatVersion.travail, EtatVersion.retiree]))


async def brouillon_de(db: AsyncSession, contenu: Contenu) -> VersionContenu | None:
    """Le brouillon de l'équipe en cours sur ce contenu retiré (spec 074), s'il en a un."""
    return await db.scalar(
        select(VersionContenu)
        .where(VersionContenu.contenu_id == contenu.id, brouillon_equipe())
        .order_by(VersionContenu.numero.desc())
        .limit(1)
    )


def version_retiree_id() -> ColumnElement[UUID]:
    """La version que le site montrait au retrait du contenu (spec 074) : celle de sa dernière décision « retirer du
    site ». Corrélée à `Contenu`."""
    return (
        select(DecisionModeration.version_id)
        .where(DecisionModeration.contenu_id == Contenu.id, DecisionModeration.decision == TypeDecision.depublier)
        .order_by(DecisionModeration.decide_le.desc(), DecisionModeration.id.desc())
        .limit(1)
        .correlate(Contenu)
        .scalar_subquery()
    )


async def version_retiree(db: AsyncSession, contenu: Contenu) -> VersionContenu:
    """La version retirée du site (spec 074), jamais une révision refusée depuis : c'est elle que l'équipe republie,
    modifie ou renvoie. Sans décision de retrait (contenu ancien), la dernière version de l'auteur."""
    version_id = await db.scalar(select(version_retiree_id()).select_from(Contenu).where(Contenu.id == contenu.id))
    retiree = await version(db, version_id)
    return retiree or await version_visible_auteur(db, contenu)


def avancer_sans_dater(contenu: Contenu) -> None:
    """Fait avancer le verrou de version sans toucher la date de modification que voit l'auteur : le brouillon de
    l'équipe (spec 074) ne fait pas remonter son contenu dans ses listes."""
    flag_modified(contenu, "modifie_le")


async def nouvelle_version(
    db: AsyncSession, contenu: Contenu, donnees: dict[str, Any], *, depuis: VersionContenu | None = None
) -> VersionContenu:
    """Une version de travail, qui reprend les photos de la version qu'elle remplace (spec 024) : `depuis`, sinon la
    version visible de l'auteur."""
    numero = (
        await db.scalar(select(func.max(VersionContenu.numero)).where(VersionContenu.contenu_id == contenu.id))
    ) or 0
    precedente = depuis.id if depuis else (await version_visible_auteur(db, contenu)).id if numero else None
    nouvelle = VersionContenu(id=uuid7(), contenu_id=contenu.id, numero=numero + 1, donnees=donnees)
    db.add(nouvelle)
    await db.flush()
    if precedente:
        await db.execute(
            insert(VersionPhoto).from_select(
                ["version_id", "photo_id", "ordre", "legende", "couverture"],
                select(
                    literal(nouvelle.id, type_=Uuid), VersionPhoto.photo_id, VersionPhoto.ordre, VersionPhoto.legende,
                    VersionPhoto.couverture,
                )
                .join(Photo, Photo.id == VersionPhoto.photo_id)
                # Une photo dont les fichiers sont effacés (refus ancien) n'est jamais reprise.
                .where(VersionPhoto.version_id == precedente, Photo.efface_le.is_(None)),
            )
        )  # fmt: skip
    contenu.version_travail_id = nouvelle.id
    return nouvelle


async def verrouiller_auteur(db: AsyncSession, auteur: Utilisateur) -> None:
    """Sérialise les créations et soumissions d'un même auteur : les plafonds se comptent sans course. Sans bloquer les
    clés étrangères : prévenir cette personne dans une autre transaction n'a pas à attendre celle-ci."""
    await db.execute(select(Utilisateur.id).where(Utilisateur.id == auteur.id).with_for_update(key_share=True))


async def dre_de(db: AsyncSession, auteur: Utilisateur) -> str | None:
    """DRE de l'établissement de l'auteur : elle fixe le périmètre de la file. Un visiteur n'en a pas : sa
    contribution ne relève que de l'équipe nationale (spec 065)."""
    if auteur.role not in {Role.eleve, Role.encadreur}:
        return None
    profil: type[Eleve | Encadreur] = Eleve if auteur.role is Role.eleve else Encadreur
    return await db.scalar(
        select(Iesg.dre_code)
        .join(Etablissement, Etablissement.iesg_id == Iesg.id)
        .join(profil, profil.etablissement_id == Etablissement.id)
        .where(profil.utilisateur_id == auteur.id)
    )


async def creer(
    db: AsyncSession,
    auteur: Utilisateur,
    type: str,
    donnees: dict[str, Any],
    *,
    parent_id: UUID | None = None,
    club_id: UUID | None = None,
) -> Contenu:
    await verrouiller_auteur(db, auteur)
    brouillons = await db.scalar(
        select(func.count())
        .select_from(Contenu)
        .where(
            Contenu.auteur_id == auteur.id,
            Contenu.type == type,
            Contenu.etat == EtatContenu.brouillon,
            Contenu.version_publiee_id.is_(None),
        )
    )
    if (brouillons or 0) >= MAX_BROUILLONS:
        raise Refus(
            f"Tu as déjà {MAX_BROUILLONS} brouillons : termine ou supprime-en un avant d'en commencer un autre.", 409
        )
    contenu = Contenu(
        id=uuid7(), type=type, auteur_id=auteur.id, etat=EtatContenu.brouillon, parent_id=parent_id, club_id=club_id
    )
    db.add(contenu)
    await db.flush()
    await nouvelle_version(db, contenu, donnees)
    return contenu


async def ouvrir_revision(db: AsyncSession, contenu: Contenu) -> VersionContenu:
    """Une révision d'un contenu en ligne, copiée de la version en ligne (texte et photos), sans changer son état :
    l'équipe la publie aussitôt (spec 067). À appeler sur un contenu verrouillé, version contrôlée."""
    publiee = await version(db, contenu.version_publiee_id)
    assert publiee is not None
    return await nouvelle_version(db, contenu, dict(publiee.donnees))


async def ouvrir_travail(db: AsyncSession, contenu: Contenu) -> VersionContenu:
    """La version de travail, ouverte au besoin à partir de la version visible (texte et photos). À appeler sur un
    contenu verrouillé, version contrôlée."""
    if contenu.etat not in MODIFIABLES:
        raise Refus(
            "Ce contenu est en cours de modération : retire-le de la file pour le modifier."
            if contenu.etat is EtatContenu.en_attente
            else "Ce contenu a été refusé : il ne peut plus être modifié.",
            409,
        )
    if contenu.etat is EtatContenu.depublie:
        # L'auteur reprend son contenu retiré : un brouillon de l'équipe (spec 074) est abandonné, et le journal le dit.
        abandonnes = await db.scalars(
            update(VersionContenu)
            .where(VersionContenu.contenu_id == contenu.id, brouillon_equipe())
            .values(etat=EtatVersion.retiree)
            .returning(VersionContenu.numero)
        )
        for numero in abandonnes.all():
            collectif = type_de(contenu.type).collectif
            journaliser(
                db, f"{contenu.type}_brouillon_abandonne",
                None if collectif else await db.get(Utilisateur, contenu.auteur_id),
                cible_type="contenu", cible_id=contenu.id, perimetre=contenu.dre_code or "national",
                details={"version": numero, "reprise_par_l_auteur": True},
            )  # fmt: skip
    travail = await version(db, contenu.version_travail_id)
    if travail is None or travail.etat is not EtatVersion.travail:
        # Une version à corriger reste dans l'historique ; un contenu publié garde sa version en ligne.
        visible = await version_visible_auteur(db, contenu)
        travail = await nouvelle_version(db, contenu, dict(visible.donnees))
    if contenu.etat in {EtatContenu.publie, EtatContenu.depublie}:
        contenu.etat = EtatContenu.brouillon
    contenu.modifie_le = datetime.now(UTC)
    return travail


async def modifier(db: AsyncSession, contenu: Contenu, donnees: dict[str, Any]) -> None:
    """À appeler sur un contenu verrouillé, version contrôlée."""
    travail = await ouvrir_travail(db, contenu)
    travail.donnees = donnees


async def soumettre(db: AsyncSession, contenu: Contenu, auteur: Utilisateur, adresse_ip: str) -> None:
    if contenu.etat not in SOUMETTABLES:
        raise Refus("Ce contenu ne peut pas être soumis dans son état actuel.", 409)
    travail = await version(db, contenu.version_travail_id)
    if travail is None or travail.etat is not EtatVersion.travail:
        raise Refus("Corrige ton contenu avant de le soumettre de nouveau.", 409)
    await verrouiller_auteur(db, auteur)
    filtre = [Contenu.type == contenu.type, Contenu.etat == EtatContenu.en_attente]
    # Un contenu collectif (spec 061) appartient à l'équipe : le plafond compte ceux de l'équipe, pas de son créateur.
    if not type_de(contenu.type).collectif:
        filtre.append(Contenu.auteur_id == auteur.id)
    en_attente = await db.scalar(select(func.count()).select_from(Contenu).where(*filtre))
    # Compté par type : des commentaires en attente ne bloquent pas un article, et l'inverse.
    plafond = type_de(contenu.type).max_en_attente
    if not type_de(contenu.type).publication_d_office and (en_attente or 0) >= plafond:
        raise Refus(
            f"Tu as déjà {plafond} {type_de(contenu.type).libelle}s en attente de modération : attends une "
            "décision avant d'en envoyer un autre.",
            409,
        )
    maintenant = datetime.now(UTC)
    travail.etat = EtatVersion.soumise
    travail.soumise_le = maintenant
    contenu.etat = EtatContenu.en_attente
    contenu.soumis_le = maintenant
    contenu.dre_code = await dre_de(db, auteur)
    journaliser(
        db, f"{contenu.type}_soumis", auteur, cible_type="contenu", cible_id=contenu.id,
        perimetre=contenu.dre_code or "national", details={"version": travail.numero}, adresse_ip=adresse_ip,
    )  # fmt: skip


async def retirer(db: AsyncSession, contenu: Contenu, auteur: Utilisateur, adresse_ip: str) -> None:
    if contenu.etat is not EtatContenu.en_attente:
        raise Refus("Ce contenu n'est pas en attente de modération.", 409)
    travail = await version(db, contenu.version_travail_id)
    assert travail is not None
    # `soumise_le` reste : un contenu déjà soumis garde son historique et ne se supprime plus.
    travail.etat = EtatVersion.travail
    contenu.etat = EtatContenu.brouillon
    contenu.soumis_le = None
    journaliser(
        db, f"{contenu.type}_retire", auteur, cible_type="contenu", cible_id=contenu.id,
        perimetre=contenu.dre_code or "national", details={"version": travail.numero}, adresse_ip=adresse_ip,
    )  # fmt: skip


async def retirer_definitivement(
    db: AsyncSession, contenu: Contenu, auteur: Utilisateur | None, adresse_ip: str | None
) -> None:
    """L'auteur retire son contenu (un commentaire, spec 025), en attente ou publié : il quitte la file et le site,
    sans décision de modérateur ; ses versions et les points acquis restent. À appeler sur un contenu verrouillé."""
    if contenu.etat not in {EtatContenu.en_attente, EtatContenu.publie}:
        raise Refus("Ce contenu n'est ni en attente ni en ligne : il ne peut plus être retiré.", 409)
    travail = await version(db, contenu.version_travail_id)
    if travail is not None and travail.etat is EtatVersion.soumise:
        travail.etat = EtatVersion.retiree
    contenu.version_travail_id = None
    contenu.version_publiee_id = None
    contenu.etat = EtatContenu.retire
    retrait = type_de(contenu.type).au_retrait
    if retrait is not None:
        await retrait(db, contenu, None)
    journaliser(
        db, f"{contenu.type}_retire", auteur, cible_type="contenu", cible_id=contenu.id,
        perimetre=contenu.dre_code or "national", details={}, adresse_ip=adresse_ip,
    )  # fmt: skip


async def jamais_soumis(db: AsyncSession, contenu: Contenu) -> bool:
    soumises = await db.scalar(
        select(func.count())
        .select_from(VersionContenu)
        .where(VersionContenu.contenu_id == contenu.id, VersionContenu.soumise_le.is_not(None))
    )
    return contenu.etat is EtatContenu.brouillon and contenu.version_publiee_id is None and not soumises


async def supprimer(db: AsyncSession, contenu: Contenu) -> None:
    """Seul un brouillon jamais soumis se supprime ; le reste garde son historique de modération."""
    if not await jamais_soumis(db, contenu):
        raise Refus("Seul un brouillon jamais soumis peut être supprimé.", 409)
    contenu.version_travail_id = None
    await db.flush()
    await db.delete(contenu)
