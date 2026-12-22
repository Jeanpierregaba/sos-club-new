"""Confirmation des affiliations par les collaborateurs (spec 020, revue par la spec 033).

Une affiliation « à confirmer » peut l'être par un encadrant du club ou, à sa place, par l'équipe (décision 2 de la
spec 033). Un collaborateur national voit toutes les affiliations ; un collaborateur de DRE, celles des clubs de sa
DRE ; pour les autres, la réponse est celle d'une demande inexistante. Les rattachements des encadrants sont
automatiques : il n'y a plus rien à valider.

Les décisions se prennent en lot : chaque demande est traitée dans son propre point de sauvegarde, et la
réponse dit lesquelles ont réussi et pourquoi les autres ont échoué.
"""

from collections.abc import Awaitable, Callable
from uuid import UUID

from sqlalchemy import ColumnElement, Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.catalogue import Action
from app.admin.dependances import Acces
from app.clubs import activation
from app.clubs.adhesions import DEJA_TRAITEE, liste_membres
from app.clubs.affiliations import confirmer_affiliation, demander_retrait, refuser_affiliation, retirer_affiliation
from app.clubs.models import CLUB_VIVANT, Adhesion, Club, EtatAdhesion
from app.clubs.requetes import encadreurs_actifs
from app.clubs.schemas import (
    AffiliationAValider,
    EchecLot,
    ElementLot,
    FileAffiliations,
    MembreClubAdmin,
    MembresDuClubAdmin,
    ResultatLot,
)
from app.comptes.inscription import Refus
from app.eleves.models import Eleve
from app.referentiel.models import Dre, Etablissement, Iesg
from app.validations import service as validations
from app.validations.models import Demandeur, DemandeValidation, EtatDemande, TypeDemande

LIMITE_FILE = 200
INTROUVABLE = "Cette demande est introuvable."
A_UN_ENCADREUR = "Ce club a un encadrant actif : c'est à lui de décider."


def dans_le_perimetre[T: Select](requete: T, acces: Acces) -> T:
    """Joint le club à sa DRE et filtre sur le périmètre du collaborateur."""
    requete = (
        requete.join(Etablissement, Etablissement.id == Club.etablissement_id)
        .join(Iesg, Iesg.id == Etablissement.iesg_id)
        .join(Dre, Dre.code == Iesg.dre_code)
    )
    if not acces.national:
        requete = requete.where(Iesg.dre_code == acces.collaborateur.perimetre_dre)
    return requete


def sans_encadreur_sql() -> ColumnElement[bool]:
    """Le club n'a aucun encadrant actif : l'équipe décide à sa place (spec 053)."""
    return ~encadreurs_actifs(Club.id).correlate(Club).exists()


async def club_sans_encadreur(db: AsyncSession, acces: Acces, club_id: UUID) -> Club:
    """Le club, verrouillé, où l'équipe peut agir : dans son périmètre, et sans encadrant actif."""
    club = await db.scalar(
        dans_le_perimetre(select(Club).where(Club.id == club_id, Club.etat.in_(CLUB_VIVANT)), acces)
        .with_for_update(of=Club)
        .execution_options(populate_existing=True)
    )
    if club is None:
        raise Refus("Ce club est introuvable.", 404)
    if await db.scalar(encadreurs_actifs(club.id).limit(1)) is not None:
        raise Refus(A_UN_ENCADREUR, 409)
    return club


async def compter_a_valider(db: AsyncSession, acces: Acces) -> int:
    """Affiliations que ce collaborateur peut confirmer (tableau de bord)."""
    adhesions = await db.scalar(
        dans_le_perimetre(
            select(func.count())
            .select_from(Adhesion)
            .join(Club, Club.id == Adhesion.club_id)
            .where(Adhesion.etat == EtatAdhesion.en_attente_validation, sans_encadreur_sql()),
            acces,
        )
    )
    return adhesions or 0


# Files ------------------------------------------------------------------------------------------------------


async def file_affiliations(db: AsyncSession, acces: Acces) -> FileAffiliations:
    requete = dans_le_perimetre(
        select(Adhesion, Eleve, Club, Etablissement.nom, Dre.nom)
        .join(Eleve, Eleve.utilisateur_id == Adhesion.eleve_id)
        .join(Club, Club.id == Adhesion.club_id)
        .where(Adhesion.etat == EtatAdhesion.en_attente_validation, sans_encadreur_sql()),
        acces,
    )
    total = await db.scalar(select(func.count()).select_from(requete.with_only_columns(Adhesion.id).subquery()))
    lignes = (await db.execute(requete.order_by(Adhesion.demande_le, Adhesion.id).limit(LIMITE_FILE))).all()
    return FileAffiliations(
        total=total or 0,
        demandes=[
            AffiliationAValider(
                id=adhesion.id,
                pseudonyme=eleve.pseudonyme,
                classe=eleve.classe.value,
                club_id=club.id,
                club_nom=club.nom,
                etablissement=etablissement,
                dre=dre,
                demande_le=adhesion.demande_le,
                confirme_le=adhesion.confirme_le,
                version=adhesion.version,
            )
            for adhesion, eleve, club, etablissement, dre in lignes
        ],
    )


# Décisions --------------------------------------------------------------------------------------------------


async def _en_lot(
    db: AsyncSession, elements: list[ElementLot], decider: Callable[[ElementLot], Awaitable[None]]
) -> ResultatLot:
    reussies: list[UUID] = []
    echecs: list[EchecLot] = []
    for element in elements:
        try:
            async with db.begin_nested():
                await decider(element)
        except Refus as refus:
            echecs.append(EchecLot(id=element.id, message=str(refus)))
        else:
            reussies.append(element.id)
    await db.commit()
    return ResultatLot(reussies=reussies, echecs=echecs)


async def _adhesion_a_decider(db: AsyncSession, acces: Acces, element: ElementLot) -> tuple[Adhesion, Club, str]:
    """Le club d'abord, l'adhésion ensuite, comme les encadrants : les décisions simultanées se suivent."""
    club_id = await db.scalar(select(Adhesion.club_id).where(Adhesion.id == element.id))
    if club_id is None:
        raise Refus(INTROUVABLE, 404)
    try:
        club = await club_sans_encadreur(db, acces, club_id)
    except Refus as refus:
        raise (Refus(INTROUVABLE, 404) if refus.statut == 404 else refus) from None
    adhesion = await db.scalar(
        select(Adhesion)
        .where(Adhesion.id == element.id, Adhesion.club_id == club.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if (
        adhesion is None
        or adhesion.etat is not EtatAdhesion.en_attente_validation
        or adhesion.version != element.version
    ):
        raise Refus(DEJA_TRAITEE, 409)
    return adhesion, club, await activation.dre_du_club(db, club.id) or ""


async def valider_affiliations(db: AsyncSession, acces: Acces, elements: list[ElementLot], ip: str) -> ResultatLot:
    async def valider(element: ElementLot) -> None:
        adhesion, club, dre = await _adhesion_a_decider(db, acces, element)
        await confirmer_affiliation(db, adhesion, club, acces.utilisateur, "collaborateur", ip, perimetre=dre)

    return await _en_lot(db, elements, valider)


async def refuser_affiliations(
    db: AsyncSession, acces: Acces, elements: list[ElementLot], motif: str, ip: str
) -> ResultatLot:
    async def refuser(element: ElementLot) -> None:
        adhesion, club, dre = await _adhesion_a_decider(db, acces, element)
        await refuser_affiliation(db, adhesion, club, acces.utilisateur, "collaborateur", motif, ip, perimetre=dre)

    return await _en_lot(db, elements, refuser)


async def membres_du_club(db: AsyncSession, acces: Acces, club_id: UUID) -> MembresDuClubAdmin:
    """La liste des membres pour un collaborateur habilité, dans son périmètre ; hors périmètre, 404."""
    club = await db.scalar(dans_le_perimetre(select(Club).where(Club.id == club_id, Club.etat.in_(CLUB_VIVANT)), acces))
    if club is None:
        raise Refus("Ce club est introuvable.", 404)
    liste = await liste_membres(db, club)
    # Spec 079 : un retrait en attente de décision se voit, et ne se redemande pas.
    en_attente = dict(
        (
            await db.execute(
                select(DemandeValidation.adhesion_id, DemandeValidation.demandeur_id)
                .join(Adhesion, Adhesion.id == DemandeValidation.adhesion_id)
                .where(
                    Adhesion.club_id == club.id,
                    DemandeValidation.type == TypeDemande.retrait_affiliation,
                    DemandeValidation.etat == EtatDemande.en_cours,
                )
            )
        ).all()
    )
    moi = acces.utilisateur.id
    membres = [
        MembreClubAdmin(
            **m.model_dump(), retrait_demande=m.id in en_attente, retrait_par_moi=en_attente.get(m.id) == moi
        )
        for m in liste.membres
    ]
    return MembresDuClubAdmin(membres=membres, encadreurs=liste.encadreurs)


async def annuler_retrait(db: AsyncSession, acces: Acces, club_id: UUID, affiliation_id: UUID, ip: str) -> None:
    """Spec 079 : le collaborateur retire sa propre demande de retrait, tant qu'elle n'est pas décidée."""
    club = await db.scalar(dans_le_perimetre(select(Club).where(Club.id == club_id), acces))
    if club is None:
        raise Refus("Ce club est introuvable.", 404)
    demande = await db.scalar(
        select(DemandeValidation)
        .join(Adhesion, Adhesion.id == DemandeValidation.adhesion_id)
        .where(
            Adhesion.id == affiliation_id,
            Adhesion.club_id == club.id,
            DemandeValidation.type == TypeDemande.retrait_affiliation,
            DemandeValidation.etat == EtatDemande.en_cours,
        )
    )
    if demande is None:
        raise Refus("Aucun retrait n'attend de décision pour cet élève.", 409)
    if demande.demandeur_id != acces.utilisateur.id:
        raise Refus("Seul l'auteur de la demande peut l'annuler.", 403)
    await validations.retirer(db, demande, acces.utilisateur, ip)
    await db.commit()


async def retirer(
    db: AsyncSession, acces: Acces, club_id: UUID, affiliation_id: UUID, version: int, motif: str, ip: str
) -> None:
    """L'équipe retire un élève confirmé d'un club de son périmètre (spec 064) ; hors périmètre, 404. Le club d'abord,
    l'adhésion ensuite, comme les encadrants : deux retraits simultanés se suivent, le second reçoit 409."""
    club = await db.scalar(
        dans_le_perimetre(select(Club).where(Club.id == club_id, Club.etat.in_(CLUB_VIVANT)), acces)
        .with_for_update(of=Club)
        .execution_options(populate_existing=True)
    )
    if club is None:
        raise Refus("Ce club est introuvable.", 404)
    adhesion = await db.scalar(
        select(Adhesion)
        .where(Adhesion.id == affiliation_id, Adhesion.club_id == club.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if adhesion is None or adhesion.etat not in (EtatAdhesion.active, EtatAdhesion.retiree):
        raise Refus("Cet élève n'est pas membre confirmé de ce club.", 404)
    if adhesion.etat is EtatAdhesion.retiree or adhesion.version != version:
        raise Refus(DEJA_TRAITEE, 409)
    # Spec 079 : immédiat pour qui peut valider les retraits ; sinon, une demande attend sa décision.
    if acces.a("retraits", Action.approuver):
        dre = await activation.dre_du_club(db, club.id)
        await retirer_affiliation(db, adhesion, club, acces.utilisateur, "equipe", motif, ip, perimetre=dre)
    else:
        await demander_retrait(db, adhesion, club, acces.utilisateur, Demandeur.equipe, motif)
    await db.commit()
