"""Les places au classement (spec 079, ADR-0024).

Qui remplit les conditions entre au classement tout seul et reçoit une place. Qui ne les remplit plus garde sa place,
affichée avec le club et la DRE du moment : une « sortie à valider » s'ouvre, et seul un super-administrateur la décide.

La garantie ne dépend pas de la cause : `synchroniser` compare les places et les conditions, quelle que soit la raison
de l'écart. Les actions connues l'appellent dans leur transaction (`retenir` avant le changement, `synchroniser`
après) ; l'API la lance aussi régulièrement, pour les causes liées au temps, qui n'ont pas d'événement.
"""

import asyncio
import logging
from collections.abc import Collection
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid7

from sqlalchemy import (
    ColumnElement,
    Select,
    and_,
    any_,
    case,
    func,
    literal,
    null,
    or_,
    select,
    union_all,
    update,
)
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.admin.journal import journaliser
from app.clubs import activation
from app.clubs.models import Adhesion, Club, EtatAdhesion, EtatRattachement, Rattachement
from app.comptes.models import Role, StatutCompte, Utilisateur
from app.db import SessionLocal
from app.eleves.models import Eleve
from app.eleves.statut import restreint_sql
from app.encadreurs.models import Encadreur, EtatVerification
from app.points.models import PLACE_GARDEE, EtatPlace, MouvementPoints, PlaceClassement, VerificationPlaces
from app.referentiel.models import Etablissement, Iesg
from app.validations.models import CauseDemande, Demandeur, DemandeValidation, EtatDemande, TypeDemande

journal = logging.getLogger(__name__)

INTERVALLE = timedelta(minutes=15)
# Au-delà, l'écran « Classement » alerte : la vérification ne tourne plus.
RETARD = timedelta(hours=1)
# Verrou consultatif : un seul processus de l'API vérifie à la fois.
VERROU = 79_024
# Une écriture en base ne dépasse pas ce nombre de lignes (limite de paramètres de PostgreSQL).
LOT = 1000


# Les conditions du classement --------------------------------------------------------------------------------------


def garde_sa_place(remplit: ColumnElement[bool]) -> ColumnElement[bool]:
    """Qui figure au classement : une place gardée, ou les conditions remplies sans sortie voulue par un
    super-administrateur. `PlaceClassement` est joint (jointure externe) par la requête appelante."""
    return or_(
        func.coalesce(PlaceClassement.etat.in_(PLACE_GARDEE), False),
        and_(func.coalesce(PlaceClassement.etat != EtatPlace.exclue, True), remplit),
    )


def dre_affichee(club_du_moment: InstrumentedAttribute[UUID]) -> ColumnElement[str]:
    """La DRE du moment pour qui est dans un club ; sinon celle de sa place, gardée quand il a quitté son club."""
    return case(
        (club_du_moment.is_not(None), Iesg.dre_code), else_=func.coalesce(PlaceClassement.dre_code, Iesg.dre_code)
    )


def _texte(cause: CauseDemande) -> ColumnElement[str]:
    return literal(cause.value)


def _cause_du_compte() -> list[tuple[ColumnElement[bool], ColumnElement[str]]]:
    return [
        (Utilisateur.statut == StatutCompte.efface, _texte(CauseDemande.compte_efface)),
        (Utilisateur.statut == StatutCompte.effacement, _texte(CauseDemande.suppression_compte)),
        (Utilisateur.statut != StatutCompte.actif, _texte(CauseDemande.compte_suspendu)),
    ]


def cause_eleve() -> ColumnElement[str]:
    """Pourquoi l'élève ne remplit plus les conditions (les mêmes que `statut.classable_sql`), ou nul s'il les remplit.
    Un ancien élève garde sa place au total historique (spec 034)."""
    return case(
        *_cause_du_compte(),
        (Utilisateur.ancien_eleve_le.is_not(None), null()),
        (Club.id.is_(None), _texte(CauseDemande.sans_affiliation)),
        (~activation.en_service(), _texte(CauseDemande.club_hors_service)),
        (restreint_sql(Eleve.utilisateur_id), _texte(CauseDemande.fiche_incomplete)),
        else_=null(),
    )


def cause_encadreur() -> ColumnElement[str]:
    return case(
        *_cause_du_compte(),
        (Encadreur.etat != EtatVerification.actif, _texte(CauseDemande.encadrant_non_verifie)),
        else_=null(),
    )


def _a_des_points(du_beneficiaire: ColumnElement[bool], colonne: ColumnElement[int]) -> ColumnElement[bool]:
    return (
        select(func.coalesce(func.sum(colonne), 0) > 0)
        .where(du_beneficiaire)
        .correlate_except(MouvementPoints)
        .scalar_subquery()
    )


def _eleves(ids: Collection[UUID] | None) -> Select:
    requete = (
        select(
            Eleve.utilisateur_id.label("utilisateur_id"),
            literal(None, type_=PlaceClassement.club_id.type).label("club_id"),
            Club.id.label("club_vif"),
            Iesg.dre_code.label("dre_vive"),
            cause_eleve().label("cause"),
            _a_des_points(MouvementPoints.utilisateur_id == Eleve.utilisateur_id, MouvementPoints.montant).label(
                "points"
            ),
        )
        .join(Utilisateur, Utilisateur.id == Eleve.utilisateur_id)
        .join(Etablissement, Etablissement.id == Eleve.etablissement_id)
        .join(Iesg, Iesg.id == Etablissement.iesg_id)
        .outerjoin(Adhesion, and_(Adhesion.eleve_id == Eleve.utilisateur_id, Adhesion.etat == EtatAdhesion.active))
        .outerjoin(Club, Club.id == Adhesion.club_id)
        .where(Utilisateur.role == Role.eleve)
    )
    return requete if ids is None else requete.where(Eleve.utilisateur_id.in_(ids))


def _encadreurs(ids: Collection[UUID] | None) -> Select:
    requete = (
        select(
            Encadreur.utilisateur_id.label("utilisateur_id"),
            literal(None, type_=PlaceClassement.club_id.type).label("club_id"),
            Rattachement.club_id.label("club_vif"),
            Iesg.dre_code.label("dre_vive"),
            cause_encadreur().label("cause"),
            _a_des_points(MouvementPoints.utilisateur_id == Encadreur.utilisateur_id, MouvementPoints.montant).label(
                "points"
            ),
        )
        .join(Utilisateur, Utilisateur.id == Encadreur.utilisateur_id)
        .join(Etablissement, Etablissement.id == Encadreur.etablissement_id)
        .join(Iesg, Iesg.id == Etablissement.iesg_id)
        .outerjoin(
            Rattachement,
            and_(Rattachement.encadreur_id == Encadreur.utilisateur_id, Rattachement.etat == EtatRattachement.actif),
        )
        .where(Utilisateur.role == Role.encadreur)
    )
    return requete if ids is None else requete.where(Encadreur.utilisateur_id.in_(ids))


def _clubs(ids: Collection[UUID] | None) -> Select:
    requete = (
        select(
            literal(None, type_=PlaceClassement.utilisateur_id.type).label("utilisateur_id"),
            Club.id.label("club_id"),
            literal(None, type_=PlaceClassement.club_id.type).label("club_vif"),
            Iesg.dre_code.label("dre_vive"),
            case((~activation.en_service(), _texte(CauseDemande.club_hors_service)), else_=null()).label("cause"),
            _a_des_points(MouvementPoints.club_id == Club.id, MouvementPoints.demi_points_club).label("points"),
        )
        .join(Etablissement, Etablissement.id == Club.etablissement_id)
        .join(Iesg, Iesg.id == Etablissement.iesg_id)
    )
    return requete if ids is None else requete.where(Club.id.in_(ids))


# La comparaison ----------------------------------------------------------------------------------------------------


@dataclass
class _Ecart:
    """Une personne ou un club, ses conditions du moment, sa place et sa sortie à valider."""

    utilisateur_id: UUID | None
    club_id: UUID | None
    club_vif: UUID | None
    dre_vive: str
    cause: str | None
    place_id: UUID | None
    etat: EtatPlace | None
    sortie_attendue: bool
    demande_id: UUID | None
    cause_demandee: str | None


async def _ecarts(db: AsyncSession, situations: list[Select]) -> list[_Ecart]:
    """Les seules lignes où la place ne correspond plus aux conditions : peu nombreuses, même sur tout le pays."""
    s = (union_all(*situations) if len(situations) > 1 else situations[0]).subquery()
    place, demande = PlaceClassement, DemandeValidation
    attendue = and_(
        s.c.cause.is_not(None),
        place.etat.in_(PLACE_GARDEE),
        ~(s.c.cause == any_(place.causes_maintenues)),
        # Sans point, rien ne s'affiche : il n'y a pas de sortie à décider.
        s.c.points,
    )
    requete = (
        select(
            s.c.utilisateur_id, s.c.club_id, s.c.club_vif, s.c.dre_vive, s.c.cause,
            place.id, place.etat, func.coalesce(attendue, False), demande.id, demande.cause,
        )
        .outerjoin(place, or_(place.utilisateur_id == s.c.utilisateur_id, place.club_id == s.c.club_id))
        .outerjoin(
            demande,
            and_(
                demande.type == TypeDemande.sortie_classement,
                demande.etat == EtatDemande.en_cours,
                or_(demande.utilisateur_id == s.c.utilisateur_id, demande.club_id == s.c.club_id),
            ),
        )
        .where(
            or_(
                and_(place.id.is_(None), s.c.cause.is_(None), s.c.points),
                and_(
                    s.c.cause.is_(None),
                    place.etat != EtatPlace.exclue,
                    or_(
                        place.etat != EtatPlace.classee,
                        place.club_fige_id.is_distinct_from(s.c.club_vif),
                        place.dre_code != s.c.dre_vive,
                    ),
                ),
                and_(attendue, or_(demande.id.is_(None), demande.cause != s.c.cause)),
                and_(demande.id.is_not(None), func.coalesce(~attendue, True)),
            )
        )
    )  # fmt: skip
    return [_Ecart(*ligne) for ligne in (await db.execute(requete)).all()]


def _par_lots[T](elements: list[T]) -> list[list[T]]:
    return [elements[i : i + LOT] for i in range(0, len(elements), LOT)]


async def _creer_places(db: AsyncSession, ecarts: list[_Ecart]) -> None:
    for lot in _par_lots([e for e in ecarts if e.place_id is None and e.cause is None]):
        await db.execute(
            insert(PlaceClassement)
            .values(
                [
                    {
                        "id": uuid7(),
                        "utilisateur_id": e.utilisateur_id,
                        "club_id": e.club_id,
                        "club_fige_id": e.club_vif,
                        "dre_code": e.dre_vive,
                    }
                    for e in lot
                ]
            )
            .on_conflict_do_nothing()
        )


async def _rafraichir_places(db: AsyncSession, ecarts: list[_Ecart]) -> None:
    """Les conditions sont remplies : la place redevient ordinaire, avec le club et la DRE du moment."""
    for e in ecarts:
        if e.place_id is None or e.cause is not None or e.etat is EtatPlace.exclue:
            continue
        valeurs = {"club_fige_id": e.club_vif, "dre_code": e.dre_vive}
        if e.etat is not EtatPlace.classee:
            valeurs |= {
                "etat": EtatPlace.classee,
                "causes_maintenues": [],
                "motif": None,
                "decide_le": None,
                "decide_par": None,
            }
        await db.execute(
            update(PlaceClassement)
            .where(PlaceClassement.id == e.place_id)
            .values(**valeurs, version=PlaceClassement.version + 1)
            .execution_options(synchronize_session=False)
        )


async def _accorder_demandes(db: AsyncSession, ecarts: list[_Ecart]) -> int:
    """Ouvre, corrige ou ferme les sorties à valider. Renvoie le nombre de demandes ouvertes."""
    a_ouvrir, a_fermer = [], []
    for e in ecarts:
        if not e.sortie_attendue:
            if e.demande_id is not None:
                a_fermer.append(e.demande_id)
        elif e.demande_id is None:
            a_ouvrir.append(e)
        elif e.cause != e.cause_demandee:
            # Une décision simultanée a pu la trancher : seule une demande encore en cours change de cause.
            await db.execute(
                update(DemandeValidation)
                .where(DemandeValidation.id == e.demande_id, DemandeValidation.etat == EtatDemande.en_cours)
                .values(cause=CauseDemande(e.cause), version=DemandeValidation.version + 1)
                .execution_options(synchronize_session=False)
            )
    for lot in _par_lots(a_fermer):
        fermees = await db.execute(
            update(DemandeValidation)
            .where(DemandeValidation.id.in_(lot), DemandeValidation.etat == EtatDemande.en_cours)
            .values(etat=EtatDemande.caduque, decide_le=datetime.now(UTC), version=DemandeValidation.version + 1)
            .returning(DemandeValidation.id, DemandeValidation.cause)
            .execution_options(synchronize_session=False)
        )
        # La cause a disparu (affiliation revenue, fiche à jour…) : la fermeture se lit au journal, sans auteur.
        for demande_id, cause in fermees.all():
            journaliser(
                db, "demande_caduque", cible_type="demande_validation", cible_id=demande_id,
                details={"type": TypeDemande.sortie_classement.value, "cause": cause.value if cause else None,
                         "raison": "cause_disparue"},
            )  # fmt: skip
    for lot in _par_lots(a_ouvrir):
        await db.execute(
            insert(DemandeValidation)
            .values(
                [
                    {
                        "id": uuid7(),
                        "type": TypeDemande.sortie_classement,
                        "utilisateur_id": e.utilisateur_id,
                        "club_id": e.club_id,
                        "cause": CauseDemande(e.cause),
                        "par": Demandeur.automatique,
                    }
                    for e in lot
                ]
            )
            # Une vérification simultanée a déjà ouvert la même demande : une seule en cours par cible.
            .on_conflict_do_nothing()
        )
    return len(a_ouvrir)


def _situations(utilisateurs: Collection[UUID], clubs: Collection[UUID]) -> list[Select]:
    situations = []
    if utilisateurs:
        situations += [_eleves(utilisateurs), _encadreurs(utilisateurs)]
    if clubs:
        situations.append(_clubs(clubs))
    return situations


async def retenir(db: AsyncSession, *, utilisateurs: Collection[UUID] = (), clubs: Collection[UUID] = ()) -> None:
    """À appeler **avant** un changement qui peut faire sortir quelqu'un : ceux qui remplissent encore les conditions
    ont leur place, avec leur club et leur DRE du moment. Ne valide pas la transaction."""
    if not (utilisateurs or clubs):
        return
    ecarts = await _ecarts(db, _situations(utilisateurs, clubs))
    await _creer_places(db, ecarts)
    await _rafraichir_places(db, ecarts)


async def synchroniser(
    db: AsyncSession, *, utilisateurs: Collection[UUID] | None = None, clubs: Collection[UUID] | None = None
) -> int:
    """Accorde les places et les sorties à valider avec les conditions du moment, pour les cibles données, ou pour tout
    le pays sans cible. Relancée, elle ne fait rien de plus. Renvoie le nombre de sorties ouvertes. Ne valide pas la
    transaction."""
    if utilisateurs is None and clubs is None:
        situations = [_eleves(None), _encadreurs(None), _clubs(None)]
    else:
        situations = _situations(utilisateurs or (), clubs or ())
    if not situations:
        return 0
    await db.flush()
    ecarts = await _ecarts(db, situations)
    await _creer_places(db, ecarts)
    await _rafraichir_places(db, ecarts)
    return await _accorder_demandes(db, ecarts)


async def membres_du_club(db: AsyncSession, club_id: UUID) -> list[UUID]:
    """Les élèves dont la place dépend du club : son changement de statut les concerne tous."""
    return list(
        await db.scalars(
            select(Adhesion.eleve_id).where(Adhesion.club_id == club_id, Adhesion.etat == EtatAdhesion.active)
        )
    )


async def entrer(db: AsyncSession, *, utilisateur_id: UUID | None, club_id: UUID | None) -> None:
    """Après un gain : la personne et le club qui n'ont pas encore de place la reçoivent, s'ils sont classables. Appelé
    à chaque crédit, donc sans rien relire de plus quand les places existent."""
    # Seulement les identifiants connus : `club_id == None` deviendrait `IS NULL`, vrai pour toutes les places.
    conditions = [PlaceClassement.utilisateur_id == utilisateur_id] if utilisateur_id is not None else []
    if club_id is not None:
        conditions.append(PlaceClassement.club_id == club_id)
    if not conditions:
        return
    ont_une_place = set(
        (
            await db.scalars(
                select(func.coalesce(PlaceClassement.utilisateur_id, PlaceClassement.club_id)).where(or_(*conditions))
            )
        ).all()
    )
    await retenir(
        db,
        utilisateurs=[i for i in (utilisateur_id,) if i is not None and i not in ont_une_place],
        clubs=[i for i in (club_id,) if i is not None and i not in ont_une_place],
    )


# Les décisions du super-administrateur ------------------------------------------------------------------------------


def _la_place(utilisateur_id: UUID | None, club_id: UUID | None) -> ColumnElement[bool]:
    if utilisateur_id is not None:
        return PlaceClassement.utilisateur_id == utilisateur_id
    return PlaceClassement.club_id == club_id


async def liberer(
    db: AsyncSession, *, utilisateur_id: UUID | None, club_id: UUID | None, par: UUID, motif: str | None
) -> None:
    """Sortie validée : la place ne retient plus personne ; elle revient d'elle-même si les conditions le sont de
    nouveau. Ne valide pas la transaction."""
    await db.execute(
        update(PlaceClassement)
        .where(_la_place(utilisateur_id, club_id), PlaceClassement.etat != EtatPlace.exclue)
        .values(
            etat=EtatPlace.liberee, causes_maintenues=[], motif=motif, decide_le=datetime.now(UTC), decide_par=par,
            version=PlaceClassement.version + 1,
        )
        .execution_options(synchronize_session=False)
    )  # fmt: skip


async def maintenir(
    db: AsyncSession,
    *,
    utilisateur_id: UUID | None,
    club_id: UUID | None,
    cause: CauseDemande,
    par: UUID,
    motif: str | None,
) -> None:
    """Sortie refusée : la place reste, et la même cause ne rouvre plus de demande. Ne valide pas la transaction."""
    await db.execute(
        update(PlaceClassement)
        .where(_la_place(utilisateur_id, club_id))
        .values(
            etat=EtatPlace.maintenue,
            causes_maintenues=func.array_append(
                func.array_remove(PlaceClassement.causes_maintenues, cause.value), cause.value
            ),
            motif=motif, decide_le=datetime.now(UTC), decide_par=par, version=PlaceClassement.version + 1,
        )
        .execution_options(synchronize_session=False)
    )  # fmt: skip


@dataclass(frozen=True)
class Situation:
    """Les conditions du moment d'une personne ou d'un club, et sa place."""

    cause: str | None
    club_vif: UUID | None
    dre_vive: str
    place: PlaceClassement | None


async def situation(db: AsyncSession, *, utilisateur_id: UUID | None, club_id: UUID | None) -> Situation | None:
    """None si la cible n'est ni un élève, ni un encadrant, ni un club. La place est verrouillée."""
    situations = _situations([utilisateur_id] if utilisateur_id else [], [club_id] if club_id else [])
    s = (union_all(*situations) if len(situations) > 1 else situations[0]).subquery()
    ligne = (await db.execute(select(s.c.cause, s.c.club_vif, s.c.dre_vive))).first()
    if ligne is None:
        return None
    place = await db.scalar(
        select(PlaceClassement)
        .where(_la_place(utilisateur_id, club_id))
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    return Situation(ligne.cause, ligne.club_vif, ligne.dre_vive, place)


async def _poser(db: AsyncSession, cible: Situation, valeurs: dict[str, object], **ids: UUID | None) -> None:
    if cible.place is None:
        db.add(PlaceClassement(club_fige_id=cible.club_vif, dre_code=cible.dre_vive, **ids, **valeurs))
    else:
        for champ, valeur in valeurs.items():
            setattr(cible.place, champ, valeur)
    await db.flush()


async def exclure(
    db: AsyncSession, cible: Situation, *, utilisateur_id: UUID | None, club_id: UUID | None, par: UUID, motif: str
) -> None:
    """Sortie voulue par le super-administrateur : la place ne revient que s'il la remet. Ne valide pas la
    transaction."""
    valeurs = {"etat": EtatPlace.exclue, "motif": motif, "decide_le": datetime.now(UTC), "decide_par": par}
    await _poser(db, cible, valeurs, utilisateur_id=utilisateur_id, club_id=club_id)


async def remettre(
    db: AsyncSession, cible: Situation, *, utilisateur_id: UUID | None, club_id: UUID | None, par: UUID, motif: str
) -> None:
    """De retour au classement : maintenue malgré la cause du moment, qui ne rouvrira pas de sortie ; classée s'il
    n'y en a pas. Ne valide pas la transaction."""
    causes = [c for c in (cible.place.causes_maintenues if cible.place else []) if c != cible.cause]
    if cible.cause is not None:
        causes.append(cible.cause)
    valeurs = {
        "etat": EtatPlace.maintenue if cible.cause else EtatPlace.classee, "causes_maintenues": causes,
        "motif": motif, "decide_le": datetime.now(UTC), "decide_par": par,
    }  # fmt: skip
    await _poser(db, cible, valeurs, utilisateur_id=utilisateur_id, club_id=club_id)


# La vérification régulière -----------------------------------------------------------------------------------------


async def verifier_tout(db: AsyncSession) -> int | None:
    """Une vérification complète, dans sa transaction. None si un autre processus la fait déjà."""
    if not await db.scalar(select(func.pg_try_advisory_xact_lock(VERROU))):
        return None
    ouvertes = await synchroniser(db)
    maintenant = datetime.now(UTC)
    await db.execute(
        insert(VerificationPlaces)
        .values(id=1, faite_le=maintenant)
        .on_conflict_do_update(index_elements=["id"], set_={"faite_le": maintenant})
    )
    await db.commit()
    return ouvertes


async def derniere_verification(db: AsyncSession) -> datetime | None:
    return await db.scalar(select(VerificationPlaces.faite_le).where(VerificationPlaces.id == 1))


async def verifier_regulierement() -> None:
    while True:
        try:
            async with SessionLocal() as db:
                ouvertes = await verifier_tout(db)
            if ouvertes:
                journal.info("Classement : %s sortie(s) à valider ouverte(s)", ouvertes)
        except Exception:  # noqa: BLE001 - une vérification manquée se refait au tour suivant ; la boucle ne s'arrête pas
            journal.exception("Vérification des places au classement impossible")
        await asyncio.sleep(INTERVALLE.total_seconds())
