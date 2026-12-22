"""Demandes de validation (spec 079, ADR-0024) : ouvrir, retirer, décider, lister.

Une suppression de compte, un retrait d'affiliation ou un changement d'établissement n'a d'effet qu'à la validation :
jusque-là, le compte, le club et le classement ne bougent pas. Les sorties du classement et les baisses de points se
décident ici aussi, par un super-administrateur seulement.

Chaque décision verrouille la demande et vérifie sa version : de deux décisions simultanées, la seconde est refusée.
"""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid7

from sqlalchemy import ColumnElement, and_, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.admin.catalogue import Action
from app.admin.journal import journaliser
from app.clubs.models import Club
from app.comptes.inscription import Refus
from app.comptes.models import Utilisateur
from app.eleves.models import Eleve
from app.encadreurs.models import Encadreur
from app.referentiel.models import Etablissement, Iesg
from app.validations.models import (
    TYPES_CLASSEMENT,
    Demandeur,
    DemandeValidation,
    EtatDemande,
    TypeDemande,
)

if TYPE_CHECKING:
    from app.admin.dependances import Acces

DEJA_TRAITEE = "Cette demande a déjà été traitée : recharge la page."
INTROUVABLE = "Cette demande est introuvable."
MOTIF_REQUIS = "Écris le motif du refus : la personne le recevra."
# Au-delà, la demande passe en rouge, en tête de liste et sur le tableau de bord.
RETARD = timedelta(days=7)

# Le module qui décide chaque type ; les sorties et les baisses restent au super-administrateur.
MODULES = {
    TypeDemande.suppression: "suppressions",
    TypeDemande.retrait_affiliation: "retraits",
    TypeDemande.changement_etablissement: "retraits",
}

logger = logging.getLogger(__name__)


# Ouvrir et retirer -------------------------------------------------------------------------------------------------


async def ouvrir(
    db: AsyncSession,
    type: TypeDemande,
    utilisateur_id: UUID,
    *,
    par: Demandeur,
    demandeur_id: UUID | None,
    motif: str | None = None,
    adhesion_id: UUID | None = None,
    etablissement_id: UUID | None = None,
) -> tuple[DemandeValidation, bool]:
    """Ouvre la demande, ou renvoie celle qui est déjà en cours pour la même personne ; le booléen dit si elle est
    nouvelle. L'index unique partiel tranche entre deux requêtes simultanées. Ne valide pas la transaction."""
    demande = await db.scalar(
        insert(DemandeValidation)
        .values(
            id=uuid7(),
            type=type,
            utilisateur_id=utilisateur_id,
            adhesion_id=adhesion_id,
            etablissement_id=etablissement_id,
            motif=motif,
            par=par,
            demandeur_id=demandeur_id,
        )
        .on_conflict_do_nothing()
        .returning(DemandeValidation)
    )
    if demande is not None:
        journaliser(
            db, "demande_ouverte", None, cible_type="demande_validation", cible_id=demande.id,
            details={"type": type.value, "par": par.value, "utilisateur_id": str(utilisateur_id)},
        )  # fmt: skip
        return demande, True
    existante = await en_cours(db, type, utilisateur_id)
    assert existante is not None
    return existante, False


async def en_cours(db: AsyncSession, type: TypeDemande, utilisateur_id: UUID) -> DemandeValidation | None:
    return await db.scalar(
        select(DemandeValidation).where(
            DemandeValidation.type == type,
            DemandeValidation.utilisateur_id == utilisateur_id,
            DemandeValidation.etat == EtatDemande.en_cours,
        )
    )


async def _verrouiller(db: AsyncSession, demande_id: UUID) -> DemandeValidation | None:
    return await db.scalar(
        select(DemandeValidation)
        .where(DemandeValidation.id == demande_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def _fermer(demande: DemandeValidation, etat: EtatDemande, par: UUID | None, motif: str | None = None) -> None:
    demande.etat = etat
    demande.decide_le = datetime.now(UTC)
    demande.decide_par = par
    demande.motif_decision = motif


async def retirer(db: AsyncSession, demande: DemandeValidation, par: Utilisateur, adresse_ip: str | None) -> None:
    """La personne qui a fait la demande la retire. Ne valide pas la transaction."""
    demande = await _verrouiller(db, demande.id) or demande
    if demande.etat is not EtatDemande.en_cours:
        raise Refus(DEJA_TRAITEE, 409)
    _fermer(demande, EtatDemande.annulee, par.id)
    journaliser(
        db, "demande_annulee", None if demande.par is Demandeur.soi else par, cible_type="demande_validation",
        cible_id=demande.id, details={"type": demande.type.value}, adresse_ip=adresse_ip,
    )  # fmt: skip


async def rendre_caduques(db: AsyncSession, utilisateur_id: UUID, types: tuple[TypeDemande, ...]) -> None:
    """Une autre décision a tranché : les demandes en cours de ces types n'ont plus d'objet."""
    await db.execute(
        update(DemandeValidation)
        .where(
            DemandeValidation.utilisateur_id == utilisateur_id,
            DemandeValidation.type.in_(types),
            DemandeValidation.etat == EtatDemande.en_cours,
        )
        .values(etat=EtatDemande.caduque, decide_le=datetime.now(UTC), version=DemandeValidation.version + 1)
        .execution_options(synchronize_session=False)
    )


# Droits et périmètre -----------------------------------------------------------------------------------------------


def peut_decider(acces: Acces, type: TypeDemande) -> bool:
    if type in TYPES_CLASSEMENT:
        return acces.collaborateur.super_admin
    return acces.a(MODULES[type], Action.approuver)


def peut_consulter(acces: Acces, type: TypeDemande) -> bool:
    if type in TYPES_CLASSEMENT:
        return acces.collaborateur.super_admin
    return acces.a(MODULES[type], Action.consulter) or acces.a(MODULES[type], Action.approuver)


_EtablissementEleve = aliased(Etablissement)
_EtablissementEncadreur = aliased(Etablissement)
_EtablissementClub = aliased(Etablissement)
_IesgEleve = aliased(Iesg)
_IesgEncadreur = aliased(Iesg)
_IesgClub = aliased(Iesg)


def dre_de_la_cible() -> ColumnElement[str]:
    """La DRE de l'établissement de la personne (ou du club) : celle qui décide d'un départ."""
    return func.coalesce(_IesgEleve.dre_code, _IesgEncadreur.dre_code, _IesgClub.dre_code)


def avec_la_dre[T](requete: T) -> T:
    """Joint ce qu'il faut pour lire `dre_de_la_cible()`."""
    return (
        requete.outerjoin(Eleve, Eleve.utilisateur_id == DemandeValidation.utilisateur_id)  # type: ignore[attr-defined]
        .outerjoin(_EtablissementEleve, _EtablissementEleve.id == Eleve.etablissement_id)
        .outerjoin(_IesgEleve, _IesgEleve.id == _EtablissementEleve.iesg_id)
        .outerjoin(Encadreur, Encadreur.utilisateur_id == DemandeValidation.utilisateur_id)
        .outerjoin(_EtablissementEncadreur, _EtablissementEncadreur.id == Encadreur.etablissement_id)
        .outerjoin(_IesgEncadreur, _IesgEncadreur.id == _EtablissementEncadreur.iesg_id)
        .outerjoin(Club, Club.id == DemandeValidation.club_id)
        .outerjoin(_EtablissementClub, _EtablissementClub.id == Club.etablissement_id)
        .outerjoin(_IesgClub, _IesgClub.id == _EtablissementClub.iesg_id)
    )


async def _dans_le_perimetre(db: AsyncSession, acces: Acces, demande: DemandeValidation) -> bool:
    if acces.national:
        return True
    dre = await db.scalar(
        avec_la_dre(select(dre_de_la_cible()).select_from(DemandeValidation)).where(DemandeValidation.id == demande.id)
    )
    return dre == acces.collaborateur.perimetre_dre


async def charger(db: AsyncSession, acces: Acces, demande_id: UUID, *, verrouiller: bool) -> DemandeValidation:
    """La demande, si le collaborateur peut la voir : hors de sa DRE ou de ses droits, elle n'existe pas pour lui."""
    demande = await (_verrouiller(db, demande_id) if verrouiller else db.get(DemandeValidation, demande_id))
    if demande is None or not peut_consulter(acces, demande.type) or not await _dans_le_perimetre(db, acces, demande):
        raise Refus(INTROUVABLE, 404)
    return demande


# Décider -----------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Decision:
    valider: bool
    version: int
    motif: str | None = None
    # Super-administrateur seulement : la sortie du classement se règle dans le même geste.
    sortir_du_classement: bool = False


async def decider(
    db: AsyncSession, acces: Acces, demande_id: UUID, decision: Decision, adresse_ip: str | None
) -> DemandeValidation:
    """Valide ou refuse la demande, et applique son effet dans la même transaction. Valide la transaction."""
    demande = await charger(db, acces, demande_id, verrouiller=True)
    if not peut_decider(acces, demande.type):
        raise Refus("Tu n'as pas le droit de décider de cette demande.", 403)
    if demande.etat is not EtatDemande.en_cours or demande.version != decision.version:
        raise Refus(DEJA_TRAITEE, 409)
    motif = (decision.motif or "").strip() or None
    if not decision.valider and motif is None:
        raise Refus(MOTIF_REQUIS, 422)
    from app.validations import effets

    if decision.valider:
        effet = await effets.appliquer(db, acces, demande, motif, adresse_ip)
        etat = EtatDemande.caduque if effet.get("sans_objet") else EtatDemande.validee
    else:
        effet = await effets.refuser(db, acces, demande, motif or "")
        etat = EtatDemande.refusee
    _fermer(demande, etat, acces.utilisateur.id, motif)
    # Un club n'a pas de compte à sortir avec lui : l'option ne vaut que pour une personne.
    personne = demande.utilisateur_id is not None
    if etat is EtatDemande.validee and decision.sortir_du_classement and acces.collaborateur.super_admin and personne:
        effet["sorti_du_classement"] = await sortir_aussi(db, acces, demande, motif)
    demande.effet = effet
    journaliser(
        db, f"demande_{etat.value}", acces.utilisateur, cible_type="demande_validation", cible_id=demande.id,
        perimetre=acces.collaborateur.perimetre_dre,
        details={"type": demande.type.value, "cause": demande.cause.value if demande.cause else None, "motif": motif,
                 "effet": effet},
        adresse_ip=adresse_ip,
    )  # fmt: skip
    await db.commit()
    if etat is EtatDemande.validee and demande.type is TypeDemande.suppression and demande.utilisateur_id:
        await _prevenir_suppression(db, demande.utilisateur_id)
    return demande


async def _prevenir_suppression(db: AsyncSession, utilisateur_id: UUID) -> None:
    """Après la validation : le compte en effacement ne lit plus ses notifications, l'avis part par e-mail s'il en a un.
    Un e-mail qui ne part pas ne défait pas la décision."""
    from app.courriel import envoi as courriel
    from app.courriel import messages

    compte = await db.get(Utilisateur, utilisateur_id)
    if compte is None or not compte.email or compte.effacement_prevu_le is None:
        return
    message = messages.suppression_validee(compte.prenom, f"{compte.effacement_prevu_le:%d/%m/%Y}")
    try:
        await courriel.envoyer(compte.email, message.sujet, message.texte, html=message.html)
    except Exception:
        logger.exception("Avis de suppression validée non envoyé au compte %s", utilisateur_id)


async def sortir_aussi(db: AsyncSession, acces: Acces, demande: DemandeValidation, motif: str | None) -> bool:
    """« Sortir aussi du classement » : la sortie ouverte pour cette personne est validée avec la demande."""
    from app.points import places

    assert demande.utilisateur_id is not None
    await places.synchroniser(db, utilisateurs=[demande.utilisateur_id])
    sortie = await en_cours(db, TypeDemande.sortie_classement, demande.utilisateur_id)
    if sortie is None:
        return False
    await places.liberer(db, utilisateur_id=sortie.utilisateur_id, club_id=None, par=acces.utilisateur.id, motif=motif)
    _fermer(sortie, EtatDemande.validee, acces.utilisateur.id, motif)
    journaliser(
        db, "demande_validee", acces.utilisateur, cible_type="demande_validation", cible_id=sortie.id,
        details={"type": sortie.type.value, "cause": sortie.cause.value if sortie.cause else None, "motif": motif},
    )  # fmt: skip
    return True


# Lire --------------------------------------------------------------------------------------------------------------

_Personne = aliased(Utilisateur)
_Demandeur = aliased(Utilisateur)


@dataclass(frozen=True)
class Filtres:
    types: tuple[TypeDemande, ...]
    etat: EtatDemande | None = EtatDemande.en_cours
    recherche: str | None = None
    page: int = 1


PAR_PAGE = 50


async def lister(db: AsyncSession, acces: Acces, filtres: Filtres) -> tuple[list[dict[str, Any]], int]:
    """Les demandes que le collaborateur peut voir, les plus anciennes en cours d'abord, celles en retard en tête."""
    types = [t for t in filtres.types if peut_consulter(acces, t)]
    if not types:
        return [], 0
    maintenant = datetime.now(UTC)
    en_retard = and_(DemandeValidation.etat == EtatDemande.en_cours, DemandeValidation.cree_le < maintenant - RETARD)
    requete = avec_la_dre(
        select(
            DemandeValidation,
            _Personne.prenom,
            _Personne.nom,
            _Personne.role,
            _Demandeur.prenom.label("demandeur_prenom"),
            _Demandeur.nom.label("demandeur_nom"),
            dre_de_la_cible().label("dre_code"),
            Etablissement.nom.label("etablissement_demande"),
            Club.nom.label("club_nom"),
            en_retard.label("en_retard"),
        ).select_from(DemandeValidation)
    )
    requete = (
        requete.outerjoin(_Personne, _Personne.id == DemandeValidation.utilisateur_id)
        .outerjoin(_Demandeur, _Demandeur.id == DemandeValidation.demandeur_id)
        .outerjoin(Etablissement, Etablissement.id == DemandeValidation.etablissement_id)
        .where(DemandeValidation.type.in_(types))
    )
    if filtres.etat is not None:
        requete = requete.where(DemandeValidation.etat == filtres.etat)
    if not acces.national:
        requete = requete.where(dre_de_la_cible() == acces.collaborateur.perimetre_dre)
    if filtres.recherche:
        # Les % et _ tapés se cherchent tels quels.
        echappe = filtres.recherche.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        motif = f"%{echappe}%"
        requete = requete.where(
            or_(
                func.unaccent(_Personne.prenom + " " + _Personne.nom).ilike(func.unaccent(motif)),
                func.unaccent(func.coalesce(Club.nom, "")).ilike(func.unaccent(motif)),
            )
        )
    total = await db.scalar(select(func.count()).select_from(requete.subquery())) or 0
    lignes = (
        await db.execute(
            requete.order_by(en_retard.desc(), DemandeValidation.cree_le, DemandeValidation.id)
            .limit(PAR_PAGE)
            .offset((max(filtres.page, 1) - 1) * PAR_PAGE)
        )
    ).all()
    return [ligne._asdict() for ligne in lignes], total


async def compter(db: AsyncSession, acces: Acces) -> dict[str, int]:
    """Les demandes en cours que le collaborateur peut décider, et celles qui attendent depuis plus de 7 jours."""
    types = [t for t in TypeDemande if peut_decider(acces, t) and t not in TYPES_CLASSEMENT]
    if not types:
        return {"en_cours": 0, "en_retard": 0}
    requete = avec_la_dre(
        select(
            func.count(),
            func.count().filter(DemandeValidation.cree_le < datetime.now(UTC) - RETARD),
        ).select_from(DemandeValidation)
    ).where(DemandeValidation.type.in_(types), DemandeValidation.etat == EtatDemande.en_cours)
    if not acces.national:
        requete = requete.where(dre_de_la_cible() == acces.collaborateur.perimetre_dre)
    total, retard = (await db.execute(requete)).one()
    return {"en_cours": total, "en_retard": retard}
