"""« Mon Club Santé » : l'espace partagé des encadrants d'un club (spec 033).

Un encadreur vérifié, rattaché au club de son établissement, y suit le statut et les effectifs, confirme ou refuse
les affiliations des élèves, retire un élève, signale le désistement d'un autre encadrant, désigne le président
et attribue les postes du bureau (spec 053).
Il voit chaque élève par le prénom et le nom de son compte, sa classe et son pseudonyme (spec 071, ADR-0022), jamais
sa fiche d'adhésion ni ses coordonnées. Pour tout autre compte, le club n'existe pas.
"""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.journal import journaliser
from app.admin.models import JournalAudit
from app.clubs import activation, bureau, postes
from app.clubs.adhesions import DEJA_TRAITEE, VIOLATION_UNICITE
from app.clubs.affiliations import confirmer_affiliation, demander_retrait, refuser_affiliation
from app.clubs.models import (
    CLUB_VIVANT,
    Adhesion,
    Club,
    EtatAdhesion,
    EtatRattachement,
    EtatSignalement,
    Poste,
    PosteBureau,
    Rattachement,
    SignalementDesistement,
)
from app.clubs.rattachements import encadreur_actif
from app.clubs.requetes import encadreurs_actifs
from app.clubs.schemas import (
    AffiliationDuClub,
    AffiliationsDuClub,
    MembreEquipe,
    MonClubSante,
    PosteAttribue,
    PosteDuBureau,
    Seuils,
    SignalementResume,
)
from app.comptes.inscription import Refus, etablissement_rattache
from app.comptes.models import StatutCompte, Utilisateur
from app.comptes.reinitialisation import reinitialiser
from app.eleves.models import Eleve, FicheEleve
from app.encadreurs.models import Encadreur
from app.validations import service as validations
from app.validations.models import Demandeur, DemandeValidation, EtatDemande, TypeDemande

INTROUVABLE = "Tu n'es rattaché à aucun club pour l'instant."


async def club_de_l_encadreur(db: AsyncSession, utilisateur: Utilisateur, *, verrouiller: bool = False) -> Club:
    """Le club vivant auquel cet encadrant vérifié est rattaché ; 403 pour un autre profil, 404 sans club."""
    await encadreur_actif(db, utilisateur)
    requete = (
        select(Club)
        .join(Rattachement, Rattachement.club_id == Club.id)
        .where(
            Rattachement.encadreur_id == utilisateur.id,
            Rattachement.etat == EtatRattachement.actif,
            Club.etat.in_(CLUB_VIVANT),
        )
    )
    if verrouiller:
        requete = requete.with_for_update(of=Club)
    club = await db.scalar(requete)
    if club is None:
        raise Refus(INTROUVABLE, 404)
    # L'attente du verrou a pu laisser passer un désistement confirmé ou une suspension : on relit (spec 053).
    if verrouiller and not await db.scalar(
        encadreurs_actifs(club.id).where(Rattachement.encadreur_id == utilisateur.id)
    ):
        raise Refus(INTROUVABLE, 404)
    return club


# Lecture ----------------------------------------------------------------------------------------------------


async def _equipe(db: AsyncSession, club: Club, utilisateur: Utilisateur) -> list[MembreEquipe]:
    signales = set(
        await db.scalars(
            select(SignalementDesistement.encadreur_id).where(
                SignalementDesistement.club_id == club.id, SignalementDesistement.etat == EtatSignalement.en_attente
            )
        )
    )
    lignes = await db.execute(
        select(Utilisateur, Encadreur)
        .join(Encadreur, Encadreur.utilisateur_id == Utilisateur.id)
        .where(Utilisateur.id.in_(encadreurs_actifs(club.id)))
        .order_by(Utilisateur.nom, Utilisateur.prenom)
    )
    return [
        MembreEquipe(
            utilisateur_id=compte.id,
            prenom=compte.prenom,
            nom=compte.nom,
            fonction=encadreur.fonction.value,
            moi=compte.id == utilisateur.id,
            signalement_en_attente=compte.id in signales,
        )
        for compte, encadreur in lignes.all()
    ]


async def _signalements(db: AsyncSession, club: Club, utilisateur: Utilisateur) -> list[SignalementResume]:
    """Les signalements faits par cet encadrant dans ce club, les plus récents d'abord."""
    lignes = await db.execute(
        select(SignalementDesistement, Utilisateur)
        .join(Utilisateur, Utilisateur.id == SignalementDesistement.encadreur_id)
        .where(SignalementDesistement.club_id == club.id, SignalementDesistement.signale_par == utilisateur.id)
        .order_by(SignalementDesistement.signale_le.desc())
        .limit(20)
    )
    return [resume_signalement(signalement, vise) for signalement, vise in lignes.all()]


def resume_signalement(signalement: SignalementDesistement, vise: Utilisateur) -> SignalementResume:
    return SignalementResume(
        id=signalement.id,
        encadreur_prenom=vise.prenom,
        encadreur_nom=vise.nom,
        motif=signalement.motif,
        etat=signalement.etat.value,
        signale_le=signalement.signale_le,
        decide_le=signalement.decide_le,
        motif_decision=signalement.motif_decision,
    )


async def _president(db: AsyncSession, utilisateur_id: UUID | None) -> tuple[str | None, str | None, str | None]:
    """Pseudonyme, prénom et nom du président ; rien sans président."""
    if utilisateur_id is None:
        return None, None, None
    ligne = (
        await db.execute(
            select(Eleve.pseudonyme, Utilisateur.prenom, Utilisateur.nom)
            .join(Utilisateur, Utilisateur.id == Eleve.utilisateur_id)
            .where(Eleve.utilisateur_id == utilisateur_id)
        )
    ).one_or_none()
    return (ligne[0], ligne[1], ligne[2]) if ligne else (None, None, None)


async def _bureau(db: AsyncSession, club: Club, axes: dict[int, str]) -> list[PosteAttribue]:
    """Les postes attribués, dans l'ordre du bureau, chacun accordé à son titulaire (spec 072)."""
    lignes = await db.execute(
        select(
            PosteBureau.poste, FicheEleve.sexe, Eleve.pseudonyme, Utilisateur.prenom, Utilisateur.nom,
            PosteBureau.adhesion_id,
        )
        .join(Adhesion, Adhesion.id == PosteBureau.adhesion_id)
        .join(Eleve, Eleve.utilisateur_id == Adhesion.eleve_id)
        .join(Utilisateur, Utilisateur.id == Adhesion.eleve_id)
        .outerjoin(FicheEleve, FicheEleve.utilisateur_id == Adhesion.eleve_id)
        .where(PosteBureau.club_id == club.id, PosteBureau.retire_le.is_(None))
    )  # fmt: skip
    attribues = [
        PosteAttribue(
            poste=p, intitule=postes.intitule(p, sexe, axes), pseudonyme=pseudo, prenom=prenom, nom=nom,
            affiliation_id=a,
        )
        for p, sexe, pseudo, prenom, nom, a in lignes.all()
    ]  # fmt: skip
    return sorted(attribues, key=lambda ligne: postes.rang(ligne.poste))


def _postes_a_pourvoir(axes: dict[int, str]) -> list[PosteDuBureau]:
    return [
        PosteDuBureau(poste=p, groupe=postes.groupe(p).value, intitule=postes.intitule(p, None, axes))
        for p in postes.ATTRIBUABLES
    ]


async def fiche(db: AsyncSession, utilisateur: Utilisateur) -> MonClubSante:
    club = await club_de_l_encadreur(db, utilisateur)
    statut = activation.statut_effectif(club, activation.maintenant())
    nb_encadreurs, nb_eleves = await activation.effectifs(db, club.id)
    a_confirmer = await db.scalar(activation.a_confirmer_sql(club.id))
    president = await _president(db, club.president_id)
    sexe = await postes.sexe_de(db, club.president_id) if club.president_id else None
    president_intitule = postes.intitule(None, sexe, {})
    axes = await postes.noms_des_axes(db)
    return MonClubSante(
        id=club.id,
        nom=club.nom,
        etablissement=await etablissement_rattache(db, club.etablissement_id),
        statut=statut.value,
        actif_le=club.actif_le,
        regularisation_jusquau=club.regularisation_jusquau if statut.value == "en_regularisation" else None,
        declare_terrain=club.declare_terrain,
        seuils=Seuils(
            encadreurs=activation.SEUIL_ENCADREURS,
            eleves=activation.SEUIL_ELEVES,
            delai_jours=activation.DELAI_REGULARISATION.days,
        ),
        nb_encadreurs=nb_encadreurs,
        nb_eleves=nb_eleves,
        a_confirmer=a_confirmer or 0,
        equipe=await _equipe(db, club, utilisateur),
        president_pseudonyme=president[0],
        president_prenom=president[1],
        president_nom=president[2],
        president_intitule=president_intitule,
        postes=_postes_a_pourvoir(axes),
        bureau=await _bureau(db, club, axes),
        mes_signalements=await _signalements(db, club, utilisateur),
    )


async def affiliations(db: AsyncSession, utilisateur: Utilisateur) -> AffiliationsDuClub:
    club = await club_de_l_encadreur(db, utilisateur)
    lignes = await db.execute(
        select(Adhesion, Eleve, Utilisateur)
        .join(Eleve, Eleve.utilisateur_id == Adhesion.eleve_id)
        .join(Utilisateur, Utilisateur.id == Adhesion.eleve_id)
        .where(
            Adhesion.club_id == club.id,
            Adhesion.etat.in_((EtatAdhesion.en_attente_validation, EtatAdhesion.active)),
            Utilisateur.statut == StatutCompte.actif,
        )
        .order_by(Adhesion.demande_le, Adhesion.id)
    )
    places = await postes.du_club(db, club)
    # Spec 079 : les retraits en attente, et qui les a demandés (seul l'auteur les annule).
    retraits_demandes = dict(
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
    a_confirmer, confirmees = [], []
    for adhesion, eleve, compte in lignes.all():
        ligne = AffiliationDuClub(
            id=adhesion.id,
            prenom=compte.prenom,
            nom=compte.nom,
            pseudonyme=eleve.pseudonyme,
            classe=eleve.classe.value,
            etat=adhesion.etat.value,
            demande_le=adhesion.demande_le,
            depuis=adhesion.decide_le,
            president=adhesion.eleve_id == club.president_id,
            poste=place.poste if (place := places.get(adhesion.eleve_id)) else None,
            intitule=place.intitule if place else None,
            version=adhesion.version,
            retrait_demande=adhesion.id in retraits_demandes,
            retrait_par_moi=retraits_demandes.get(adhesion.id) == utilisateur.id,
        )
        (confirmees if adhesion.etat is EtatAdhesion.active else a_confirmer).append(ligne)
    confirmees.sort(key=lambda a: (not a.president, a.nom.casefold(), a.prenom.casefold(), a.pseudonyme.casefold()))
    return AffiliationsDuClub(a_confirmer=a_confirmer, confirmees=confirmees)


# Décisions sur les affiliations ------------------------------------------------------------------------------


async def _affiliation(
    db: AsyncSession, club: Club, affiliation_id: UUID, version: int, etat: EtatAdhesion
) -> Adhesion:
    adhesion = await db.scalar(
        select(Adhesion).where(Adhesion.id == affiliation_id, Adhesion.club_id == club.id).with_for_update()
    )
    if adhesion is None:
        raise Refus("Cette affiliation est introuvable.", 404)
    if adhesion.etat is not etat or adhesion.version != version:
        raise Refus(DEJA_TRAITEE, 409)
    return adhesion


async def confirmer(
    db: AsyncSession, utilisateur: Utilisateur, affiliation_id: UUID, version: int, adresse_ip: str
) -> AffiliationsDuClub:
    club = await club_de_l_encadreur(db, utilisateur, verrouiller=True)
    adhesion = await _affiliation(db, club, affiliation_id, version, EtatAdhesion.en_attente_validation)
    await confirmer_affiliation(db, adhesion, club, utilisateur, "encadreur", adresse_ip)
    await db.commit()
    return await affiliations(db, utilisateur)


async def refuser(
    db: AsyncSession, utilisateur: Utilisateur, affiliation_id: UUID, motif: str, version: int, adresse_ip: str
) -> AffiliationsDuClub:
    club = await club_de_l_encadreur(db, utilisateur, verrouiller=True)
    adhesion = await _affiliation(db, club, affiliation_id, version, EtatAdhesion.en_attente_validation)
    await refuser_affiliation(db, adhesion, club, utilisateur, "encadreur", motif, adresse_ip)
    await db.commit()
    return await affiliations(db, utilisateur)


async def retirer(
    db: AsyncSession, utilisateur: Utilisateur, affiliation_id: UUID, motif: str, version: int, adresse_ip: str
) -> AffiliationsDuClub:
    """Spec 079 : le retrait part à l'équipe ; l'élève reste membre jusqu'à sa validation."""
    club = await club_de_l_encadreur(db, utilisateur, verrouiller=True)
    adhesion = await _affiliation(db, club, affiliation_id, version, EtatAdhesion.active)
    await demander_retrait(db, adhesion, club, utilisateur, Demandeur.encadreur, motif)
    await db.commit()
    return await affiliations(db, utilisateur)


async def annuler_retrait(
    db: AsyncSession, utilisateur: Utilisateur, affiliation_id: UUID, adresse_ip: str
) -> AffiliationsDuClub:
    """L'encadrant retire la demande de retrait qu'il a faite ; celle d'un autre, ou de l'équipe, ne se retire pas
    ici."""
    club = await club_de_l_encadreur(db, utilisateur, verrouiller=True)
    demande = await db.scalar(
        select(DemandeValidation)
        .join(Adhesion, Adhesion.id == DemandeValidation.adhesion_id)
        .where(
            DemandeValidation.adhesion_id == affiliation_id,
            Adhesion.club_id == club.id,
            DemandeValidation.type == TypeDemande.retrait_affiliation,
            DemandeValidation.etat == EtatDemande.en_cours,
            DemandeValidation.par == Demandeur.encadreur,
        )
    )
    if demande is None:
        raise Refus(DEJA_TRAITEE, 409)
    if demande.demandeur_id != utilisateur.id:
        raise Refus("Seul l'encadrant qui a demandé ce retrait peut l'annuler.", 403)
    await validations.retirer(db, demande, utilisateur, adresse_ip)
    await db.commit()
    return await affiliations(db, utilisateur)


# Désistement et président ------------------------------------------------------------------------------------


async def signaler_desistement(
    db: AsyncSession, utilisateur: Utilisateur, encadreur_id: UUID, motif: str, adresse_ip: str
) -> SignalementResume:
    """Le signalement ne retire personne : l'équipe le confirme ou le rejette (spec 033, point 12)."""
    club = await club_de_l_encadreur(db, utilisateur)
    if encadreur_id == utilisateur.id:
        raise Refus("Tu ne peux pas signaler ton propre désistement.")
    vise = await db.scalar(encadreurs_actifs(club.id).where(Rattachement.encadreur_id == encadreur_id))
    if vise is None:
        raise Refus("Cet encadrant ne fait pas partie de ton club.", 404)
    signalement = SignalementDesistement(
        club_id=club.id, encadreur_id=encadreur_id, signale_par=utilisateur.id, motif=motif
    )
    db.add(signalement)
    try:
        await db.flush()
    except IntegrityError as erreur:
        await db.rollback()
        if getattr(erreur.orig, "sqlstate", None) != VIOLATION_UNICITE:
            raise
        raise Refus("Un signalement attend déjà l'équipe pour cet encadrant.", 409) from None
    journaliser(
        db,
        "desistement_signale",
        utilisateur,
        cible_type="club",
        cible_id=club.id,
        perimetre=await activation.dre_du_club(db, club.id),
        details={"signalement_id": str(signalement.id), "encadreur_id": str(encadreur_id)},
        adresse_ip=adresse_ip,
    )
    await db.commit()
    compte = await db.get(Utilisateur, encadreur_id)
    assert compte is not None
    await db.refresh(signalement)
    return resume_signalement(signalement, compte)


async def designer_president(
    db: AsyncSession, utilisateur: Utilisateur, affiliation_id: UUID, adresse_ip: str
) -> MonClubSante:
    club = await club_de_l_encadreur(db, utilisateur, verrouiller=True)
    await bureau.designer_president(db, club, affiliation_id, utilisateur, "encadreur", adresse_ip)
    await db.commit()
    return await fiche(db, utilisateur)


async def attribuer_poste(
    db: AsyncSession, utilisateur: Utilisateur, poste: Poste, affiliation_id: UUID, adresse_ip: str
) -> MonClubSante:
    club = await club_de_l_encadreur(db, utilisateur, verrouiller=True)
    await bureau.attribuer(db, club, poste, affiliation_id, utilisateur, adresse_ip)
    await db.commit()
    return await fiche(db, utilisateur)


async def retirer_poste(db: AsyncSession, utilisateur: Utilisateur, poste: Poste, adresse_ip: str) -> MonClubSante:
    club = await club_de_l_encadreur(db, utilisateur, verrouiller=True)
    await bureau.retirer(db, club, poste, utilisateur, adresse_ip)
    await db.commit()
    return await fiche(db, utilisateur)


# Réinitialisation du mot de passe d'un membre (spec 039, Q4) -------------------------------------------------

PLAFOND_REINITIALISATIONS = 10
FENETRE_REINITIALISATIONS = timedelta(hours=24)


async def reinitialiser_membre(
    db: AsyncSession, utilisateur: Utilisateur, affiliation_id: UUID, motif: str, adresse_ip: str
) -> str:
    """Un membre confirmé du club de l'encadrant reçoit un mot de passe provisoire, rendu une seule fois. Au plus 10
    par encadrant sur 24 heures : un verrou par encadrant fait passer ses requêtes l'une après l'autre."""
    club = await club_de_l_encadreur(db, utilisateur)
    if not activation.est_en_service(club):
        raise Refus("Ton club n'est pas en service : la réinitialisation passe par l'équipe des Clubs Santé.", 403)
    await db.execute(select(func.pg_advisory_xact_lock(func.hashtext(f"reinitialisation:{utilisateur.id}"))))
    deja = await db.scalar(
        select(func.count())
        .select_from(JournalAudit)
        .where(
            JournalAudit.action == "mot_de_passe_reinitialise",
            JournalAudit.auteur_id == utilisateur.id,
            JournalAudit.quand > datetime.now(UTC) - FENETRE_REINITIALISATIONS,
        )
    )
    if (deja or 0) >= PLAFOND_REINITIALISATIONS:
        raise Refus(
            f"Tu as déjà fait {PLAFOND_REINITIALISATIONS} réinitialisations en 24 heures : pour les suivantes, "
            "contacte l'équipe des Clubs Santé.",
            429,
        )
    adhesion = await db.scalar(
        select(Adhesion)
        .where(Adhesion.id == affiliation_id, Adhesion.club_id == club.id, Adhesion.etat == EtatAdhesion.active)
        .with_for_update()
    )
    if adhesion is None:
        raise Refus("Ce membre est introuvable.", 404)
    eleve = await db.get(Utilisateur, adhesion.eleve_id, with_for_update=True)
    if eleve is None:
        raise Refus("Ce membre est introuvable.", 404)
    if eleve.statut is not StatutCompte.actif:
        raise Refus("Le compte de cet élève est suspendu : l'équipe des Clubs Santé s'en occupe.", 409)
    provisoire = await reinitialiser(
        db, eleve, utilisateur, motif, adresse_ip, par=f"{utilisateur.prenom} {utilisateur.nom}".strip(),
        details={"par": "encadreur", "club": str(club.id)},
    )  # fmt: skip
    await db.commit()
    return provisoire
