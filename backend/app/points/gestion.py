"""Le module « Classement » (spec 079, ADR-0024) : super-administrateur seulement.

Trois vues : le classement tel que l'équipe le voit (personnes masquées et sorties comprises), les sorties et les
baisses à valider, et l'historique des décisions. Quatre gestes sur une ligne : masquer, réafficher, sortir, remettre.
Chaque geste exige un motif et va au journal. Les points se corrigent au registre (spec 036).
"""

import logging
from bisect import bisect_right
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum
from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, Select, String, and_, case, cast, func, literal, null, or_, select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.admin.dependances import Acces
from app.admin.journal import journaliser
from app.admin.journal_contexte import requete as journal_avec_contexte
from app.clubs import activation
from app.clubs.models import Adhesion, Club, EtatAdhesion, EtatRattachement, Rattachement
from app.comptes.inscription import Refus
from app.comptes.models import Role, StatutCompte, Utilisateur
from app.eleves.models import Eleve
from app.encadreurs.models import Encadreur
from app.points import places
from app.points.classements import Categorie, Periode, conditions_eleve, conditions_encadreur
from app.points.models import EtatPlace, MouvementPoints, PlaceClassement, Semestre
from app.points.places import cause_eleve, cause_encadreur, dre_affichee, garde_sa_place
from app.points.service import semestre_en_cours
from app.referentiel.models import Dre, Etablissement, Iesg
from app.validations import service as validations
from app.validations.models import TYPES_CLASSEMENT, CauseDemande, DemandeValidation, EtatDemande, TypeDemande

logger = logging.getLogger(__name__)
PAR_PAGE = 50
# Au plus, d'un coup, dans « À valider ».
LOT_MAX = 50


class EtatLigne(StrEnum):
    classe = "classe"
    a_valider = "a_valider"
    maintenu = "maintenu"
    masque = "masque"
    sorti = "sorti"


class Tri(StrEnum):
    rang = "rang"
    points = "points"
    nom = "nom"
    date = "date"


class Geste(StrEnum):
    masquer = "masquer"
    reafficher = "reafficher"
    sortir = "sortir"
    remettre = "remettre"


@dataclass(frozen=True)
class Filtres:
    categorie: Categorie = Categorie.eleves
    periode: Periode = Periode.semestre
    recherche: str | None = None
    dres: tuple[str, ...] = ()
    iesgs: tuple[UUID, ...] = ()
    etablissements: tuple[UUID, ...] = ()
    clubs: tuple[UUID, ...] = ()
    etats: tuple[EtatLigne, ...] = ()
    causes: tuple[CauseDemande, ...] = ()
    points_min: float | None = None
    points_max: float | None = None
    rang_min: int | None = None
    rang_max: int | None = None
    # La date de la dernière décision sur la place (le tri « Dernière décision »).
    du: date | None = None
    au: date | None = None
    tri: Tri = Tri.rang
    inverse: bool = False
    page: int = 1


def _motif_like(texte: str) -> ColumnElement[str]:
    echappe = texte.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return func.unaccent(f"%{echappe.lower()}%")


def _texte_cherche(*colonnes: ColumnElement[Any]) -> ColumnElement[str]:
    return func.unaccent(func.lower(func.concat_ws(" ", *colonnes)))


# Le classement vu par l'équipe -------------------------------------------------------------------------------------


def _points_par(colonne: Any, valeur: Any, semestre: Semestre | None, periode: Periode) -> Select:
    requete = select(colonne.label("cible_id"), func.sum(valeur).label("points")).group_by(colonne)
    if periode is Periode.semestre and semestre is not None:
        requete = requete.where(MouvementPoints.semestre_id == semestre.id)
    return requete.where(colonne.is_not(None)).subquery()


def _personnes(categorie: Categorie, periode: Periode, semestre: Semestre | None) -> Select:
    """Toutes les personnes de la catégorie qui ont des points sur la période, classées ou non."""
    eleves = categorie is Categorie.eleves
    profil = Eleve if eleves else Encadreur
    points = _points_par(MouvementPoints.utilisateur_id, MouvementPoints.montant, semestre, periode)
    club_affiche = aliased(Club, name="club_affiche")
    sortie = aliased(DemandeValidation, name="sortie")
    if eleves:
        lien_club = Adhesion.club_id
        lien = and_(Adhesion.eleve_id == Eleve.utilisateur_id, Adhesion.etat == EtatAdhesion.active)
        figure, cause = garde_sa_place(conditions_eleve()), cause_eleve()
    else:
        lien_club = Rattachement.club_id
        lien = and_(Rattachement.encadreur_id == Encadreur.utilisateur_id, Rattachement.etat == EtatRattachement.actif)
        figure, cause = garde_sa_place(conditions_encadreur()), cause_encadreur()
    requete = (
        select(
            Utilisateur.id.label("utilisateur_id"),
            literal(None, type_=Club.id.type).label("club_cible_id"),
            Utilisateur.prenom,
            Utilisateur.nom,
            Utilisateur.identifiant,
            (Eleve.pseudonyme if eleves else literal(None, type_=String)).label("pseudonyme"),
            (Utilisateur.statut == StatutCompte.efface).label("efface"),
            Utilisateur.masquer_des_classements.label("masque"),
            club_affiche.id.label("club_id"),
            club_affiche.nom.label("club"),
            Etablissement.id.label("etablissement_id"),
            Etablissement.nom.label("etablissement"),
            Iesg.id.label("iesg_id"),
            Iesg.nom.label("iesg"),
            Dre.code.label("dre_code"),
            Dre.nom.label("dre"),
            points.c.points,
            figure.label("figure"),
            cause.label("cause"),
            PlaceClassement.etat.label("etat_place"),
            PlaceClassement.motif.label("motif_place"),
            PlaceClassement.decide_le,
            sortie.id.label("sortie_id"),
            sortie.version.label("sortie_version"),
            sortie.cause.label("sortie_cause"),
        )
        .select_from(profil)
        .join(Utilisateur, Utilisateur.id == profil.utilisateur_id)
        .join(points, points.c.cible_id == profil.utilisateur_id)
        .join(Etablissement, Etablissement.id == profil.etablissement_id)
        .join(Iesg, Iesg.id == Etablissement.iesg_id)
        .outerjoin(PlaceClassement, PlaceClassement.utilisateur_id == profil.utilisateur_id)
        .outerjoin(Adhesion if eleves else Rattachement, lien)
        .outerjoin(Club, Club.id == lien_club)
        .outerjoin(club_affiche, club_affiche.id == func.coalesce(lien_club, PlaceClassement.club_fige_id))
        .join(Dre, Dre.code == dre_affichee(lien_club))
        .outerjoin(
            sortie,
            and_(
                sortie.utilisateur_id == profil.utilisateur_id,
                sortie.type == TypeDemande.sortie_classement,
                sortie.etat == EtatDemande.en_cours,
            ),
        )
        .where(Utilisateur.role == (Role.eleve if eleves else Role.encadreur), points.c.points > 0)
    )
    if eleves and periode is Periode.semestre:
        # Un ancien élève garde le total historique, jamais le classement du semestre (spec 034).
        requete = requete.where(Utilisateur.ancien_eleve_le.is_(None))
    return requete


def _clubs(periode: Periode, semestre: Semestre | None) -> Select:
    points = _points_par(MouvementPoints.club_id, MouvementPoints.demi_points_club, semestre, periode)
    sortie = aliased(DemandeValidation, name="sortie")
    return (
        select(
            literal(None, type_=Utilisateur.id.type).label("utilisateur_id"),
            Club.id.label("club_cible_id"),
            literal(None, type_=String).label("prenom"),
            Club.nom.label("nom"),
            literal(None, type_=String).label("identifiant"),
            literal(None, type_=String).label("pseudonyme"),
            literal(False).label("efface"),
            literal(False).label("masque"),
            Club.id.label("club_id"),
            Club.nom.label("club"),
            Etablissement.id.label("etablissement_id"),
            Etablissement.nom.label("etablissement"),
            Iesg.id.label("iesg_id"),
            Iesg.nom.label("iesg"),
            Dre.code.label("dre_code"),
            Dre.nom.label("dre"),
            (points.c.points / 2.0).label("points"),
            garde_sa_place(activation.en_service()).label("figure"),
            case((~activation.en_service(), literal(CauseDemande.club_hors_service.value)), else_=null()).label(
                "cause"
            ),
            PlaceClassement.etat.label("etat_place"),
            PlaceClassement.motif.label("motif_place"),
            PlaceClassement.decide_le,
            sortie.id.label("sortie_id"),
            sortie.version.label("sortie_version"),
            sortie.cause.label("sortie_cause"),
        )
        .join(points, points.c.cible_id == Club.id)
        .join(Etablissement, Etablissement.id == Club.etablissement_id)
        .join(Iesg, Iesg.id == Etablissement.iesg_id)
        .join(Dre, Dre.code == Iesg.dre_code)
        .outerjoin(PlaceClassement, PlaceClassement.club_id == Club.id)
        .outerjoin(
            sortie,
            and_(
                sortie.club_id == Club.id,
                sortie.type == TypeDemande.sortie_classement,
                sortie.etat == EtatDemande.en_cours,
            ),
        )
        .where(points.c.points > 0)
    )


def _vue(categorie: Categorie, periode: Periode, semestre: Semestre | None) -> Any:
    """Chaque ligne, son rang parmi ceux qui figurent au classement, et son état."""
    base = (_clubs if categorie is Categorie.clubs else lambda p, s: _personnes(categorie, p, s))(periode, semestre)
    s = base.subquery()
    rang = case((s.c.figure, func.rank().over(partition_by=s.c.figure, order_by=s.c.points.desc())), else_=null())
    etat = case(
        (~s.c.figure, literal(EtatLigne.sorti.value)),
        (s.c.sortie_id.is_not(None), literal(EtatLigne.a_valider.value)),
        (s.c.etat_place == EtatPlace.maintenue, literal(EtatLigne.maintenu.value)),
        else_=literal(EtatLigne.classe.value),
    )
    return select(s, rang.label("rang"), etat.label("etat")).subquery()


def _filtrer(v: Any, filtres: Filtres) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = []
    if filtres.recherche and filtres.recherche.strip():
        texte = _texte_cherche(v.c.prenom, v.c.nom, v.c.pseudonyme, v.c.identifiant, v.c.club, v.c.etablissement)
        conditions.append(texte.like(_motif_like(filtres.recherche)))
    for colonne, valeurs in (
        (v.c.dre_code, filtres.dres),
        (v.c.iesg_id, filtres.iesgs),
        (v.c.etablissement_id, filtres.etablissements),
        (v.c.club_id, filtres.clubs),
    ):
        if valeurs:
            conditions.append(colonne.in_(valeurs))
    if filtres.etats:
        conditions.append(
            or_(*[v.c.masque.is_(True) if e is EtatLigne.masque else v.c.etat == e.value for e in filtres.etats])
        )
    if filtres.causes:
        conditions.append(func.coalesce(v.c.sortie_cause, v.c.cause).in_([c.value for c in filtres.causes]))
    if filtres.points_min is not None:
        conditions.append(v.c.points >= filtres.points_min)
    if filtres.points_max is not None:
        conditions.append(v.c.points <= filtres.points_max)
    if filtres.rang_min is not None:
        conditions.append(v.c.rang >= filtres.rang_min)
    if filtres.rang_max is not None:
        conditions.append(v.c.rang <= filtres.rang_max)
    conditions.extend(_bornes(v.c.decide_le, filtres.du, filtres.au))
    return conditions


def _ordre(v: Any, tri: Tri, inverse: bool) -> list[Any]:
    nom = func.lower(func.coalesce(v.c.pseudonyme, func.concat_ws(" ", v.c.prenom, v.c.nom)))
    principal = {
        Tri.rang: v.c.rang.asc(),
        Tri.points: v.c.points.desc(),
        Tri.nom: nom.asc(),
        Tri.date: v.c.decide_le.desc(),
    }[tri]
    if inverse:
        principal = {
            Tri.rang: v.c.rang.desc(),
            Tri.points: v.c.points.asc(),
            Tri.nom: nom.desc(),
            Tri.date: v.c.decide_le.asc(),
        }[tri]
    return [principal.nulls_last(), v.c.points.desc(), nom, v.c.utilisateur_id, v.c.club_cible_id]


def _ligne(ligne: Any) -> dict[str, Any]:
    d = dict(ligne._mapping)
    d.pop("total_lignes", None)
    d["points"] = float(d["points"]) if d["club_cible_id"] else int(d["points"])
    d["cause"] = d.pop("sortie_cause") or d["cause"]
    return d


async def lister(db: AsyncSession, filtres: Filtres) -> tuple[list[dict[str, Any]], int, Semestre | None]:
    semestre = await semestre_en_cours(db)
    if filtres.periode is Periode.semestre and semestre is None:
        return [], 0, None
    v = _vue(filtres.categorie, filtres.periode, semestre)
    conditions = _filtrer(v, filtres)
    # Le total vient avec la page : le classement n'est calculé qu'une fois. Une page au-delà de la fin le recompte.
    lignes = (
        await db.execute(
            select(v, func.count().over().label("total_lignes"))
            .where(*conditions)
            .order_by(*_ordre(v, filtres.tri, filtres.inverse))
            .limit(PAR_PAGE)
            .offset((max(filtres.page, 1) - 1) * PAR_PAGE)
        )
    ).all()
    if lignes:
        total = int(lignes[0].total_lignes)
    elif filtres.page > 1:
        total = await db.scalar(select(func.count()).select_from(v).where(*conditions)) or 0
    else:
        total = 0
    return [_ligne(ligne) for ligne in lignes], total, semestre


async def noms_choisis(db: AsyncSession, etablissements: tuple[UUID, ...], clubs: tuple[UUID, ...]) -> dict[UUID, str]:
    """Le nom des établissements et des clubs filtrés, pour leurs pastilles, même sans aucune ligne à l'écran."""
    noms: dict[UUID, str] = {}
    if etablissements:
        noms |= dict(
            (
                await db.execute(
                    select(Etablissement.id, Etablissement.nom).where(Etablissement.id.in_(etablissements))
                )
            ).all()
        )
    if clubs:
        noms |= dict((await db.execute(select(Club.id, Club.nom).where(Club.id.in_(clubs)))).all())
    return noms


# Les gestes ---------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Cible:
    utilisateur_id: UUID | None = None
    club_id: UUID | None = None


INTROUVABLE = "Cette personne ou ce club ne figure pas au classement."


async def agir(db: AsyncSession, acces: Acces, cible: Cible, geste: Geste, motif: str, adresse_ip: str | None) -> None:
    """Un geste du super-administrateur sur une ligne. Valide la transaction."""
    motif = motif.strip()
    if geste in (Geste.masquer, Geste.reafficher):
        await _masquer(db, acces, cible, geste is Geste.masquer, motif, adresse_ip)
    else:
        await _sortir_ou_remettre(db, acces, cible, geste is Geste.sortir, motif, adresse_ip)
    await db.commit()


async def _masquer(
    db: AsyncSession, acces: Acces, cible: Cible, masquer: bool, motif: str, adresse_ip: str | None
) -> None:
    """Le masquage ne vaut que pour les classements publics : rangs personnels, club et clôtures le comptent."""
    if cible.utilisateur_id is None:
        raise Refus("Un club ne se masque pas : sors-le du classement si besoin.", 422)
    personne = await db.get(Utilisateur, cible.utilisateur_id, with_for_update=True)
    if personne is None or personne.role not in (Role.eleve, Role.encadreur):
        raise Refus(INTROUVABLE, 404)
    if personne.masquer_des_classements is masquer:
        raise Refus("C'est déjà fait : recharge la page.", 409)
    personne.masquer_des_classements = masquer
    journaliser(
        db, "classements_masques" if masquer else "classements_montres", acces.utilisateur, cible_type="utilisateur",
        cible_id=personne.id, details={"par": "equipe", "motif": motif}, adresse_ip=adresse_ip,
    )  # fmt: skip


def _sortie_en_cours(cible: Cible) -> Select:
    return select(DemandeValidation).where(
        DemandeValidation.type == TypeDemande.sortie_classement,
        DemandeValidation.etat == EtatDemande.en_cours,
        DemandeValidation.utilisateur_id == cible.utilisateur_id
        if cible.utilisateur_id
        else DemandeValidation.club_id == cible.club_id,
    )


async def _sortir_ou_remettre(
    db: AsyncSession, acces: Acces, cible: Cible, sortir: bool, motif: str, adresse_ip: str | None
) -> None:
    if (cible.utilisateur_id is None) == (cible.club_id is None):
        raise Refus(INTROUVABLE, 404)
    # La demande d'abord, puis la place, comme une décision (`validations.decider`) : deux gestes croisés ne
    # s'attendent pas l'un l'autre.
    await db.execute(_sortie_en_cours(cible).with_for_update())
    await places.synchroniser(
        db,
        utilisateurs=[cible.utilisateur_id] if cible.utilisateur_id else [],
        clubs=[cible.club_id] if cible.club_id else [],
    )
    situation = await places.situation(db, utilisateur_id=cible.utilisateur_id, club_id=cible.club_id)
    if situation is None:
        raise Refus(INTROUVABLE, 404)
    exclue = situation.place is not None and situation.place.etat is EtatPlace.exclue
    figure = situation.place is not None and situation.place.etat in (EtatPlace.classee, EtatPlace.maintenue)
    figure = figure or (situation.cause is None and not exclue)
    if sortir == (not figure):
        raise Refus("C'est déjà fait : recharge la page.", 409)
    ids = {"utilisateur_id": cible.utilisateur_id, "club_id": cible.club_id}
    if sortir:
        await places.exclure(db, situation, **ids, par=acces.utilisateur.id, motif=motif)
    else:
        await places.remettre(db, situation, **ids, par=acces.utilisateur.id, motif=motif)
    # La sortie à valider est tranchée par le geste.
    sortie = await db.scalar(_sortie_en_cours(cible).with_for_update())
    if sortie is not None:
        validations._fermer(sortie, EtatDemande.validee if sortir else EtatDemande.refusee, acces.utilisateur.id, motif)
    journaliser(
        db, "classement_sorti" if sortir else "classement_remis", acces.utilisateur,
        cible_type="utilisateur" if cible.utilisateur_id else "club", cible_id=cible.utilisateur_id or cible.club_id,
        details={"motif": motif, "cause": situation.cause}, adresse_ip=adresse_ip,
    )  # fmt: skip


# À valider ---------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class FiltresDemandes:
    types: tuple[TypeDemande, ...] = TYPES_CLASSEMENT
    causes: tuple[CauseDemande, ...] = ()
    recherche: str | None = None
    du: date | None = None
    au: date | None = None
    page: int = 1


def _bornes(colonne: Any, du: date | None, au: date | None) -> list[ColumnElement[bool]]:
    conditions = []
    if du is not None:
        conditions.append(colonne >= datetime.combine(du, time.min, tzinfo=UTC))
    # Le 31/12/9999 n'a pas de lendemain : borné à la fin de sa journée, sans débordement.
    if au is not None and au < date.max:
        conditions.append(colonne < datetime.combine(au + timedelta(days=1), time.min, tzinfo=UTC))
    return conditions


@dataclass
class _Effet:
    rang_avant: int | None = None
    points_avant: float | None = None
    rang_apres: int | None = None
    points_apres: float | None = None


async def _effets(db: AsyncSession, semestre: Semestre | None, lignes: list[Any]) -> dict[UUID, _Effet]:
    """Rang et points avant, puis après la décision, sur le classement du semestre (ou le total sans semestre). Chaque
    demande est évaluée seule : deux baisses du même élève montrent chacune leur effet. Une baisse s'écrit toujours
    dans le semestre en cours, même pour un gain d'un semestre passé (`points.service.annuler`)."""
    periode = Periode.semestre if semestre is not None else Periode.historique
    effets: dict[UUID, _Effet] = {}
    for categorie in Categorie:
        if categorie is Categorie.clubs:
            cibles = {ligne.club_id for ligne in lignes if ligne.club_id}
            colonne = "club_cible_id"
            concernees = [ligne for ligne in lignes if ligne.club_id]
        else:
            role = Role.eleve if categorie is Categorie.eleves else Role.encadreur
            concernees = [ligne for ligne in lignes if ligne.role is role and not ligne.club_id]
            cibles = {ligne.utilisateur_id for ligne in concernees}
            colonne = "utilisateur_id"
        if not cibles:
            continue
        v = _vue(categorie, periode, semestre)
        actuels = {
            getattr(r, colonne): r for r in (await db.execute(select(v).where(getattr(v.c, colonne).in_(cibles)))).all()
        }
        # Les points de tous ceux qui figurent, lus une fois : le rang après se compte sans relire le classement.
        figurants = sorted(float(p) for p in await db.scalars(select(v.c.points).where(v.c.figure)))
        for ligne in concernees:
            cle = ligne.club_id if categorie is Categorie.clubs else ligne.utilisateur_id
            actuel = actuels.get(cle)
            points = float(actuel.points) if actuel else 0.0
            effet = _Effet(rang_avant=actuel.rang if actuel else None, points_avant=points)
            if ligne.type is TypeDemande.sortie_classement:
                effet.points_apres = points
            else:
                # Un club compte la moitié des points de ses membres (demi-points) : le gain du seul club aussi.
                baisse = (ligne.demi_points_club or 0) / 2 if categorie is Categorie.clubs else (ligne.montant or 0)
                effet.points_apres = points - baisse
                if actuel is not None and actuel.rang is not None:
                    devant = len(figurants) - bisect_right(figurants, effet.points_apres)
                    if points > effet.points_apres:
                        devant -= 1  # la cible elle-même, comptée avec ses points d'avant
                    effet.rang_apres = devant + 1 if effet.points_apres > 0 else None
            effets[ligne.id] = effet
    return effets


async def a_valider(db: AsyncSession, filtres: FiltresDemandes) -> tuple[list[dict[str, Any]], int]:
    """Les sorties et les baisses en cours, les plus anciennes d'abord, avec leur effet."""
    personne = aliased(Utilisateur, name="personne")
    club = aliased(Club, name="club_cible")
    requete = (
        select(
            DemandeValidation.id,
            DemandeValidation.type,
            DemandeValidation.cause,
            DemandeValidation.motif,
            DemandeValidation.par,
            DemandeValidation.cree_le,
            DemandeValidation.version,
            DemandeValidation.utilisateur_id,
            DemandeValidation.club_id,
            personne.prenom,
            personne.nom,
            personne.identifiant,
            personne.role,
            Eleve.pseudonyme,
            club.nom.label("club_nom"),
            MouvementPoints.montant,
            MouvementPoints.demi_points_club,
            MouvementPoints.motif.label("mouvement_motif"),
        )
        .outerjoin(personne, personne.id == DemandeValidation.utilisateur_id)
        .outerjoin(Eleve, Eleve.utilisateur_id == DemandeValidation.utilisateur_id)
        .outerjoin(club, club.id == DemandeValidation.club_id)
        .outerjoin(MouvementPoints, MouvementPoints.id == DemandeValidation.mouvement_id)
        .where(
            DemandeValidation.type.in_([t for t in filtres.types if t in TYPES_CLASSEMENT]),
            DemandeValidation.etat == EtatDemande.en_cours,
            *_bornes(DemandeValidation.cree_le, filtres.du, filtres.au),
        )
    )
    if filtres.causes:
        requete = requete.where(DemandeValidation.cause.in_(filtres.causes))
    if filtres.recherche and filtres.recherche.strip():
        texte = _texte_cherche(personne.prenom, personne.nom, personne.identifiant, Eleve.pseudonyme, club.nom)
        requete = requete.where(texte.like(_motif_like(filtres.recherche)))
    total = await db.scalar(select(func.count()).select_from(requete.subquery())) or 0
    lignes = (
        await db.execute(
            requete.order_by(DemandeValidation.cree_le, DemandeValidation.id)
            .limit(PAR_PAGE)
            .offset((max(filtres.page, 1) - 1) * PAR_PAGE)
        )
    ).all()
    effets = await _effets(db, await semestre_en_cours(db), lignes)
    resultat = []
    for ligne in lignes:
        d = dict(ligne._mapping)
        d["en_retard"] = d["cree_le"] < datetime.now(UTC) - validations.RETARD
        d["effet"] = effets.get(ligne.id, _Effet()).__dict__
        resultat.append(d)
    return resultat, total


@dataclass(frozen=True)
class ADecider:
    id: UUID
    version: int


@dataclass
class Bilan:
    traitees: int = 0
    erreurs: list[dict[str, Any]] = field(default_factory=list)


async def decider_lot(
    db: AsyncSession,
    acces: Acces,
    demandes: list[ADecider],
    valider: bool,
    motif: str | None,
    adresse_ip: str | None,
) -> Bilan:
    """Jusqu'à 50 demandes avec le même motif. Chacune est décidée dans sa transaction : une demande déjà traitée
    n'empêche pas les autres."""
    bilan = Bilan()
    for demande in demandes[:LOT_MAX]:
        try:
            trouvee = await db.get(DemandeValidation, demande.id)
            if trouvee is None or trouvee.type not in TYPES_CLASSEMENT:
                raise Refus(validations.INTROUVABLE, 404)
            await validations.decider(
                db, acces, demande.id, validations.Decision(valider, demande.version, motif), adresse_ip
            )
            bilan.traitees += 1
        except Refus as refus:
            await db.rollback()
            bilan.erreurs.append({"id": demande.id, "message": str(refus)})
        except DBAPIError:
            # Un verrou en conflit, par exemple : celle-ci échoue, les décisions déjà prises restent au bilan.
            await db.rollback()
            logger.exception("Décision du lot impossible")
            bilan.erreurs.append({"id": demande.id, "message": "Cette demande n'a pas pu être décidée : réessaie."})
    return bilan


# L'historique des décisions ---------------------------------------------------------------------------------------

ACTIONS_DECISIONS = (
    "demande_validee", "demande_refusee", "demande_caduque", "classement_sorti", "classement_remis",
    "classements_masques", "classements_montres",
)  # fmt: skip
GESTES_SANS_TYPE = ("classement_sorti", "classement_remis", "classements_masques", "classements_montres")


@dataclass(frozen=True)
class FiltresDecisions:
    actions: tuple[str, ...] = ()
    recherche: str | None = None
    du: date | None = None
    au: date | None = None
    page: int = 1


async def decisions(db: AsyncSession, filtres: FiltresDecisions) -> tuple[list[dict[str, Any]], int]:
    """Les décisions de classement, des plus récentes aux plus anciennes : demandes tranchées et gestes. Une
    opposition faite par la personne avant la spec 079 y figure aussi, sans auteur de l'équipe."""
    j = journal_avec_contexte().subquery()
    type_demande = j.c.details["type"].astext
    actions = [a for a in (filtres.actions or ACTIONS_DECISIONS) if a in ACTIONS_DECISIONS]
    requete = select(
        j.c.id,
        j.c.quand,
        j.c.action,
        j.c.auteur_libelle,
        j.c.details,
        j.c.concerne_id,
        j.c.concerne_prenom,
        j.c.concerne_nom,
        j.c.concerne_pseudonyme,
        j.c.concerne_profil,
        j.c.club_id,
        j.c.club_nom,
        j.c.dre_code,
    ).where(
        j.c.action.in_(actions),
        or_(j.c.action.in_(GESTES_SANS_TYPE), type_demande.in_([t.value for t in TYPES_CLASSEMENT])),
        *_bornes(j.c.quand, filtres.du, filtres.au),
    )
    if filtres.recherche and filtres.recherche.strip():
        texte = _texte_cherche(
            j.c.concerne_prenom, j.c.concerne_nom, j.c.concerne_pseudonyme, j.c.club_nom, j.c.auteur_libelle,
            cast(j.c.details["motif"].astext, String),
        )  # fmt: skip
        requete = requete.where(texte.like(_motif_like(filtres.recherche)))
    total = await db.scalar(select(func.count()).select_from(requete.subquery())) or 0
    lignes = (
        await db.execute(
            requete.order_by(j.c.quand.desc(), j.c.id.desc())
            .limit(PAR_PAGE)
            .offset((max(filtres.page, 1) - 1) * PAR_PAGE)
        )
    ).all()
    return [dict(ligne._mapping) for ligne in lignes], total


# La pastille --------------------------------------------------------------------------------------------------------


async def resume(db: AsyncSession) -> dict[str, Any]:
    retard = datetime.now(UTC) - validations.RETARD
    # Les sorties d'élèves changent le classement que le gel d'un semestre photographie ; une baisse validée, elle,
    # s'écrit dans le semestre en cours, jamais dans celui qu'on gèle.
    sortie_eleve = and_(
        DemandeValidation.type == TypeDemande.sortie_classement,
        DemandeValidation.utilisateur_id.in_(select(Utilisateur.id).where(Utilisateur.role == Role.eleve)),
    )
    total, en_retard, sorties_eleves = (
        await db.execute(
            select(
                func.count(), func.count().filter(DemandeValidation.cree_le < retard), func.count().filter(sortie_eleve)
            ).where(DemandeValidation.type.in_(TYPES_CLASSEMENT), DemandeValidation.etat == EtatDemande.en_cours)
        )
    ).one()
    verifiee = await places.derniere_verification(db)
    return {
        "a_valider": total,
        "en_retard": en_retard,
        "sorties_eleves": sorties_eleves,
        "derniere_verification": verifiee,
        "verification_en_retard": verifiee is None or verifiee < datetime.now(UTC) - places.RETARD,
    }
