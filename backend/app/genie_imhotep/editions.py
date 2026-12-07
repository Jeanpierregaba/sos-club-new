"""Éditions du championnat (spec 068) : créer, modifier, lire. Une seule édition ouverte aux inscriptions à la fois."""

from datetime import UTC, date, datetime
from uuid import UUID

from sqlalchemy import ColumnElement, and_, func, or_, select, text, true
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.dependances import Acces
from app.admin.journal import journaliser
from app.clubs.models import Club
from app.comptes.inscription import Refus
from app.genie_imhotep.models import Edition, EtatInscriptionGenie, Inscription
from app.genie_imhotep.schemas import (
    CompteursGenie,
    EditionGenieAdmin,
    EditionGenieClub,
    EditionGenieEntree,
    EditionGenieModification,
    EditionsGenieAdmin,
)
from app.referentiel.models import Etablissement, Iesg

INTROUVABLE = "Cette édition n'existe pas."
CHANGEE = "L'édition a changé : recharge la page."
DEJA_PRISE = "Cette édition existe déjà : son numéro ou son année scolaire est pris."
CLOSE = "Cette édition est close : elle ne change plus."


def aujourdhui() -> date:
    # Le Togo vit à l'heure UTC : la date du jour est la même pour tous.
    return datetime.now(UTC).date()


def ouverte(edition: Edition, jour: date | None = None) -> bool:
    jour = jour or aujourdhui()
    return (
        edition.close_le is None
        and edition.inscriptions_du is not None
        and edition.inscriptions_au is not None
        and edition.inscriptions_du <= jour <= edition.inscriptions_au
    )


async def lire(db: AsyncSession, edition_id: UUID, *, verrouiller: bool = False) -> Edition:
    requete = select(Edition).where(Edition.id == edition_id)
    if verrouiller:
        requete = requete.with_for_update()
    edition = await db.scalar(requete)
    if edition is None:
        raise Refus(INTROUVABLE, 404)
    return edition


async def courante(db: AsyncSession) -> Edition | None:
    """L'édition ouverte aux inscriptions, sinon la plus récente."""
    jour = aujourdhui()
    ouverte_ = await db.scalar(
        select(Edition).where(
            Edition.close_le.is_(None), Edition.inscriptions_du <= jour, Edition.inscriptions_au >= jour
        )
    )
    return ouverte_ or await db.scalar(select(Edition).order_by(Edition.numero.desc()).limit(1))


def vue_club(edition: Edition) -> EditionGenieClub:
    return EditionGenieClub(
        id=edition.id,
        numero=edition.numero,
        annee_scolaire=edition.annee_scolaire,
        inscriptions_du=edition.inscriptions_du,
        inscriptions_au=edition.inscriptions_au,
        coup_envoi=edition.coup_envoi,
        ouverte=ouverte(edition),
        close=edition.close_le is not None,
    )


def filtre_perimetre(acces: Acces) -> ColumnElement[bool]:
    """Les inscriptions des clubs de la DRE du collaborateur ; toutes au national."""
    if acces.national:
        return true()
    return Inscription.club_id.in_(
        select(Club.id)
        .join(Etablissement, Etablissement.id == Club.etablissement_id)
        .join(Iesg, Iesg.id == Etablissement.iesg_id)
        .where(Iesg.dre_code == acces.collaborateur.perimetre_dre)
    )


async def _compteurs(db: AsyncSession, acces: Acces) -> dict[UUID, CompteursGenie]:
    lignes = await db.execute(
        select(Inscription.edition_id, Inscription.etat, func.count())
        .where(filtre_perimetre(acces))
        .group_by(Inscription.edition_id, Inscription.etat)
    )
    compteurs: dict[UUID, CompteursGenie] = {}
    champs = {
        EtatInscriptionGenie.brouillon: "brouillons",
        EtatInscriptionGenie.envoyee: "envoyees",
        EtatInscriptionGenie.validee: "validees",
        EtatInscriptionGenie.a_corriger: "a_corriger",
    }
    for edition_id, etat, nombre in lignes:
        setattr(compteurs.setdefault(edition_id, CompteursGenie()), champs[etat], nombre)
    return compteurs


async def _vue_admin(db: AsyncSession, edition: Edition, compteurs: CompteursGenie) -> EditionGenieAdmin:
    champion = await db.scalar(select(Club.nom).where(Club.id == edition.champion_club_id))
    return EditionGenieAdmin(
        id=edition.id,
        numero=edition.numero,
        annee_scolaire=edition.annee_scolaire,
        inscriptions_du=edition.inscriptions_du,
        inscriptions_au=edition.inscriptions_au,
        coup_envoi=edition.coup_envoi,
        close_le=edition.close_le,
        ouverte=ouverte(edition),
        champion=champion,
        version=edition.version,
        inscriptions=compteurs,
    )


async def liste(db: AsyncSession, acces: Acces) -> EditionsGenieAdmin:
    editions = (await db.scalars(select(Edition).order_by(Edition.numero.desc()))).all()
    compteurs = await _compteurs(db, acces)
    return EditionsGenieAdmin(
        editions=[await _vue_admin(db, e, compteurs.get(e.id, CompteursGenie())) for e in editions]
    )


async def detail(db: AsyncSession, acces: Acces, edition_id: UUID) -> EditionGenieAdmin:
    edition = await lire(db, edition_id)
    return await _vue_admin(db, edition, (await _compteurs(db, acces)).get(edition.id, CompteursGenie()))


async def _verifier_dates(db: AsyncSession, edition_id: UUID | None, du: date | None, au: date | None) -> None:
    """Deux éditions non closes n'ont jamais leurs inscriptions ouvertes en même temps."""
    if du is None or au is None:
        return
    # Les créations et les changements de dates passent un par un : deux éditions ne s'ouvrent pas ensemble.
    await db.execute(text("LOCK TABLE genie_edition IN SHARE ROW EXCLUSIVE MODE"))
    chevauche = await db.scalar(
        select(Edition.numero).where(
            Edition.close_le.is_(None),
            Edition.id != edition_id if edition_id else true(),
            and_(Edition.inscriptions_du <= au, Edition.inscriptions_au >= du),
        )
    )
    if chevauche is not None:
        raise Refus(f"La {chevauche}e édition est déjà ouverte aux inscriptions sur ces dates.")


async def _deja_prise(db: AsyncSession, edition_id: UUID | None, numero: int, annee: str) -> None:
    autre = await db.scalar(
        select(Edition.id).where(
            or_(Edition.numero == numero, Edition.annee_scolaire == annee),
            Edition.id != edition_id if edition_id else true(),
        )
    )
    if autre is not None:
        raise Refus(DEJA_PRISE, 409)


async def creer(db: AsyncSession, acces: Acces, entree: EditionGenieEntree, ip: str) -> EditionGenieAdmin:
    await _deja_prise(db, None, entree.numero, entree.annee_scolaire)
    await _verifier_dates(db, None, entree.inscriptions_du, entree.inscriptions_au)
    edition = Edition(**entree.model_dump(), cree_par=acces.utilisateur.id)
    db.add(edition)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise Refus(DEJA_PRISE, 409) from None
    journaliser(
        db, "genie_edition_creee", acces.utilisateur, cible_type="genie_edition", cible_id=edition.id,
        perimetre="national", details={"numero": edition.numero, "annee_scolaire": edition.annee_scolaire},
        adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
    return await _vue_admin(db, edition, CompteursGenie())


async def modifier(
    db: AsyncSession, acces: Acces, edition_id: UUID, entree: EditionGenieModification, ip: str
) -> EditionGenieAdmin:
    edition = await lire(db, edition_id, verrouiller=True)
    if edition.version != entree.version:
        raise Refus(CHANGEE, 409)
    if edition.close_le is not None:
        raise Refus(CLOSE, 409)
    changements = {
        champ: valeur
        for champ, valeur in entree.model_dump(exclude_unset=True, exclude={"version"}).items()
        if valeur != getattr(edition, champ)
    }
    if not changements:
        return await detail(db, acces, edition.id)

    inscrits = await db.scalar(select(func.count()).where(Inscription.edition_id == edition.id))
    if inscrits:
        # Des clubs se sont inscrits sur ces dates : on ne peut plus que repousser la clôture, ou le coup d'envoi.
        figes = set(changements) - {"inscriptions_au", "coup_envoi"}
        au = changements.get("inscriptions_au")
        if figes or (
            "inscriptions_au" in changements
            and (au is None or (edition.inscriptions_au is not None and au < edition.inscriptions_au))
        ):
            raise Refus(
                "Des clubs sont déjà inscrits : seules la clôture des inscriptions, à repousser, et la date du coup "
                "d'envoi peuvent encore changer.",
                409,
            )

    try:
        apres = EditionGenieEntree.model_validate(
            {
                "numero": changements.get("numero", edition.numero),
                "annee_scolaire": changements.get("annee_scolaire", edition.annee_scolaire),
                "inscriptions_du": changements.get("inscriptions_du", edition.inscriptions_du),
                "inscriptions_au": changements.get("inscriptions_au", edition.inscriptions_au),
                "coup_envoi": changements.get("coup_envoi", edition.coup_envoi),
            }
        )
    except ValueError as erreur:
        raise Refus(_premier_message(erreur)) from None
    await _deja_prise(db, edition.id, apres.numero, apres.annee_scolaire)
    if {"inscriptions_du", "inscriptions_au"} & set(changements):
        await _verifier_dates(db, edition.id, apres.inscriptions_du, apres.inscriptions_au)
    for champ, valeur in changements.items():
        setattr(edition, champ, valeur)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise Refus(DEJA_PRISE, 409) from None
    journaliser(
        db, "genie_edition_modifiee", acces.utilisateur, cible_type="genie_edition", cible_id=edition.id,
        perimetre="national", details={"numero": edition.numero, "champs": sorted(changements)}, adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
    return await detail(db, acces, edition.id)


def _premier_message(erreur: ValueError) -> str:
    erreurs = getattr(erreur, "errors", None)
    if callable(erreurs):
        for detail_ in erreurs():
            message = str(detail_.get("msg", ""))
            return message.removeprefix("Value error, ")
    return str(erreur)
