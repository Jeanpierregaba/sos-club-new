"""L'effet d'une demande validée ou refusée (spec 079). Rien n'est validé ici : `service.decider` le fait.

Un effet renvoie ce qu'il a constaté, gardé avec la décision et au journal. `sans_objet` dit qu'il n'y avait plus rien à
faire (l'élève a déjà quitté le club, le gain est déjà annulé) : la demande se ferme alors sans effet.
"""

from typing import TYPE_CHECKING, Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.journal import journaliser
from app.clubs.models import Adhesion, Club, EtatAdhesion
from app.comptes.inscription import Refus, etablissement_actif
from app.comptes.models import StatutCompte, Utilisateur
from app.eleves.models import Eleve
from app.notifications.service import notifier
from app.points import places
from app.points import service as points
from app.points.models import MouvementPoints
from app.validations.models import Demandeur, DemandeValidation, TypeDemande
from app.validations.service import rendre_caduques

if TYPE_CHECKING:
    from app.admin.dependances import Acces

SANS_OBJET: dict[str, Any] = {"sans_objet": True}


async def _compte(db: AsyncSession, demande: DemandeValidation) -> Utilisateur:
    compte = await db.get(Utilisateur, demande.utilisateur_id, with_for_update=True, populate_existing=True)
    assert compte is not None
    return compte


async def appliquer(
    db: AsyncSession, acces: Acces, demande: DemandeValidation, motif: str | None, adresse_ip: str | None
) -> dict[str, Any]:
    match demande.type:
        case TypeDemande.suppression:
            return await _supprimer(db, acces, demande, adresse_ip)
        case TypeDemande.retrait_affiliation:
            return await _retirer(db, acces, demande, adresse_ip)
        case TypeDemande.changement_etablissement:
            return await _changer(db, acces, demande, adresse_ip)
        case TypeDemande.baisse_points:
            return await _baisser(db, acces, demande)
        case TypeDemande.sortie_classement:
            await places.liberer(
                db, utilisateur_id=demande.utilisateur_id, club_id=demande.club_id, par=acces.utilisateur.id,
                motif=motif,
            )  # fmt: skip
            return {"place": "liberee"}


async def refuser(db: AsyncSession, acces: Acces, demande: DemandeValidation, motif: str) -> dict[str, Any]:
    """Le refus ne change rien ; la personne concernée, ou celle qui a demandé, reçoit le motif."""
    match demande.type:
        case TypeDemande.suppression if demande.par is Demandeur.soi:
            # Une demande de l'équipe (un parent qui a écrit) n'était pas la sienne : le motif reste au journal.
            assert demande.utilisateur_id is not None
            notifier(
                db, demande.utilisateur_id, "suppression_refusee", "Ta demande de suppression est refusée",
                f"Motif : « {motif} ». Ton compte reste ouvert ; tu peux refaire une demande.", "/mon-espace",
            )  # fmt: skip
        case TypeDemande.retrait_affiliation:
            # L'élève n'est prévenu que d'un retrait validé ; l'encadrant qui l'a demandé reçoit la raison.
            if demande.par is Demandeur.encadreur and demande.demandeur_id is not None:
                notifier(
                    db, demande.demandeur_id, "retrait_refuse", "Ta demande de retrait est refusée",
                    f"L'élève reste membre du club. Motif : « {motif} ».", "/mon-club-sante",
                )  # fmt: skip
        case TypeDemande.changement_etablissement:
            assert demande.utilisateur_id is not None
            notifier(
                db, demande.utilisateur_id, "changement_refuse", "Ton changement d'établissement est refusé",
                f"Tu restes dans ton établissement et ton club. Motif : « {motif} ».", "/mon-espace",
            )  # fmt: skip
        case TypeDemande.sortie_classement:
            assert demande.cause is not None
            await places.maintenir(
                db, utilisateur_id=demande.utilisateur_id, club_id=demande.club_id, cause=demande.cause,
                par=acces.utilisateur.id, motif=motif,
            )  # fmt: skip
        case TypeDemande.baisse_points:
            pass
    return {}


async def _supprimer(
    db: AsyncSession, acces: Acces, demande: DemandeValidation, adresse_ip: str | None
) -> dict[str, Any]:
    from app.comptes import effacement

    compte = await _compte(db, demande)
    if compte.statut is not StatutCompte.actif and compte.statut is not StatutCompte.suspendu:
        return SANS_OBJET
    # Un retrait ou un changement d'établissement en attente n'a plus d'objet.
    await rendre_caduques(db, compte.id, (TypeDemande.retrait_affiliation, TypeDemande.changement_etablissement))
    # Un compte suspendu le redevient si la personne garde son compte : la suppression ne lève pas la suspension.
    statut_avant = compte.statut.value
    prevu = await effacement.ouvrir_delai(db, compte, acces.utilisateur, adresse_ip)
    return {"effacement_prevu_le": prevu.isoformat(), "statut_avant": statut_avant}


async def _retirer(
    db: AsyncSession, acces: Acces, demande: DemandeValidation, adresse_ip: str | None
) -> dict[str, Any]:
    from app.clubs.affiliations import retirer_affiliation

    adhesion = await db.scalar(
        select(Adhesion)
        .where(Adhesion.id == demande.adhesion_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if adhesion is None or adhesion.etat is not EtatAdhesion.active:
        return SANS_OBJET
    club = await db.get(Club, adhesion.club_id, with_for_update=True)
    assert club is not None and demande.motif is not None
    par = "encadreur" if demande.par is Demandeur.encadreur else "equipe"
    await retirer_affiliation(
        db,
        adhesion,
        club,
        acces.utilisateur,
        par,
        demande.motif,
        adresse_ip,
        perimetre=acces.collaborateur.perimetre_dre,
    )
    return {"club_id": str(club.id)}


async def _changer(
    db: AsyncSession, acces: Acces, demande: DemandeValidation, adresse_ip: str | None
) -> dict[str, Any]:
    from app.clubs.affiliations import changer_etablissement_eleve

    compte = await _compte(db, demande)
    eleve = await db.get(Eleve, compte.id, with_for_update=True, populate_existing=True)
    assert eleve is not None and demande.etablissement_id is not None
    if eleve.etablissement_id == demande.etablissement_id:
        return SANS_OBJET
    try:
        await etablissement_actif(db, demande.etablissement_id)
    except Refus:
        raise Refus("L'établissement demandé n'est plus actif : refuse ce changement avec un motif.", 409) from None
    avant = eleve.etablissement_id
    await changer_etablissement_eleve(db, compte, demande.etablissement_id, adresse_ip or "")
    eleve.etablissement_id = demande.etablissement_id
    journaliser(
        db, "profil_eleve_modifie", acces.utilisateur, cible_type="utilisateur", cible_id=compte.id,
        details={"avant": {"etablissement_id": str(avant)}, "apres": {"etablissement_id": str(eleve.etablissement_id)}},
        adresse_ip=adresse_ip,
    )  # fmt: skip
    notifier(
        db, compte.id, "changement_valide", "Ton changement d'établissement est accepté",
        "Ton affiliation au club de ton nouvel établissement attend la confirmation de son encadrant.", "/mon-espace",
    )  # fmt: skip
    return {"avant": str(avant), "apres": str(eleve.etablissement_id)}


async def _baisser(db: AsyncSession, acces: Acces, demande: DemandeValidation) -> dict[str, Any]:
    mouvement = await db.get(MouvementPoints, demande.mouvement_id)
    assert mouvement is not None
    # L'unicité de l'annulation tranche, même sous deux validations simultanées : les points ne baissent qu'une fois.
    ligne = await points.annuler(db, mouvement, valide_par=acces.utilisateur.id, motif=demande.motif)
    if ligne is None:
        return SANS_OBJET
    return {"montant": ligne.montant}
