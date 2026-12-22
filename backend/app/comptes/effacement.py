"""Effacement d'un compte (spec 063, loi n° 2019-014 art. 39 et suivants).

L'intéressé demande l'effacement avec son mot de passe ; depuis la spec 079, la demande attend la validation de l'équipe
et le compte reste ouvert jusque-là. Validée, elle ouvre 30 jours pour changer d'avis, pendant lesquels le compte ne
compte plus nulle part (statut `effacement`). La tâche quotidienne efface ensuite le compte ; l'équipe peut aussi
effacer tout de suite, sur demande écrite. Effacer, c'est réécrire les lignes, jamais les supprimer : le registre des
points, le journal, les contenus et les décisions gardent leurs clés (ADR-0004, « rien ne se supprime »). Les
contributions publiées restent, signées « Ancien membre ».

Tâche quotidienne, sur le VPS (`deploy/README.md`) : `python -m app.comptes.effacement`.
"""

import asyncio
import logging
import secrets
import sys
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import UUID

from sqlalchemy import case, delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.journal import journaliser
from app.admin.models import CodeSecours, DoubleAuth
from app.agenda.models import Evenement, ReponseEvenement
from app.cartes.models import Carte
from app.certification.models import Certificat, EtatCertificat
from app.clubs.affiliations import clore_rattachements, recalculer_clubs_du_membre
from app.clubs.models import ADHESION_EN_COURS, CLUB_VIVANT, Adhesion, Club, EtatAdhesion
from app.clubs.requetes import liberer_poste
from app.comptes.inscription import Refus
from app.comptes.models import LienMotDePasse, Role, StatutCompte, TentativeConnexion, Utilisateur
from app.comptes.motdepasse import hacher, verifier
from app.comptes.service import TropDEssais, _reserver_essai, _supprimer_essai, couper_sessions, empreinte
from app.eleves.models import Eleve, FicheEleve, FicheEleveAxe, FicheEleveParcours
from app.encadreurs.models import Encadreur, EtatVerification, Fonction
from app.genie_imhotep.models import Participant
from app.moderation.models import Contenu, EtatContenu, EtatVersion, VersionContenu
from app.moderation.service import retirer_definitivement
from app.notifications.models import Notification
from app.notifications.service import notifier
from app.points import places
from app.points.models import CandidatCloture, ClassementAnnuel, PlaceClassement
from app.quiz.models import EtatTentative, TentativeQuiz
from app.validations import service as validations
from app.validations.models import TYPES_DEPART, Demandeur, DemandeValidation, EtatDemande, TypeDemande
from app.visiteurs.models import CodeConfirmation, Visiteur

journal = logging.getLogger(__name__)

DELAI = timedelta(days=30)
ROLES = (Role.eleve, Role.encadreur, Role.visiteur)
# La signature publique d'un compte effacé, et le nom qui remplace le sien.
ANCIEN_MEMBRE = "Ancien membre"
PRENOM, NOM = "Ancien", "membre"
MOTIF_RETRAIT = "Compte effacé."
PRESIDENT = "Tu présides ton club : désigne d'abord un autre président avant de supprimer ton compte."
TROP_D_ESSAIS = "Trop d'essais. Réessaie dans 15 minutes."
PRESIDENT_EQUIPE = "Ce compte préside un club : désigne d'abord un autre président."

Par = Literal["soi", "tache", "equipe"]


async def _preside(db: AsyncSession, utilisateur_id: UUID) -> bool:
    return (
        await db.scalar(select(Club.id).where(Club.president_id == utilisateur_id, Club.etat.in_(CLUB_VIVANT)).limit(1))
        is not None
    )


async def demander(
    db: AsyncSession, utilisateur: Utilisateur, mot_de_passe: str, adresse_ip: str
) -> DemandeValidation | datetime:
    """Spec 079 : la demande part à l'équipe ; le compte reste ouvert jusqu'à sa validation. Une demande en cours est
    renvoyée telle quelle, comme l'échéance d'un délai déjà ouvert.

    Les actions de la personne sur ses propres données sont journalisées sans libellé d'auteur : la cible suffit, et le
    journal, en ajout seul, ne pourra pas être réécrit à l'effacement (spec 063, « Le journal d'audit »)."""
    if utilisateur.role not in ROLES:
        raise Refus("Un compte de l'équipe se ferme depuis l'écran des collaborateurs.", 403)
    # Les essais partagent la limite de la connexion, comme le changement de mot de passe : une session volée ne
    # permet pas de deviner le mot de passe, ni d'occuper le serveur avec des hachages.
    try:
        essai = await _reserver_essai(db, empreinte(utilisateur.identifiant), adresse_ip)
    except TropDEssais:
        raise Refus(TROP_D_ESSAIS, 429) from None
    if not await verifier(utilisateur.mot_de_passe_hash, mot_de_passe):
        await db.execute(update(TentativeConnexion).where(TentativeConnexion.id == essai.id).values(en_cours=False))
        await db.commit()
        raise Refus("Ton mot de passe est incorrect.", 403)
    await _supprimer_essai(db, essai)
    compte = await db.get(Utilisateur, utilisateur.id, with_for_update=True, populate_existing=True)
    assert compte is not None
    if compte.statut is StatutCompte.effacement and compte.effacement_prevu_le is not None:
        return compte.effacement_prevu_le
    if await _preside(db, compte.id):
        raise Refus(PRESIDENT, 409)
    demande, nouvelle = await validations.ouvrir(
        db, TypeDemande.suppression, compte.id, par=Demandeur.soi, demandeur_id=compte.id
    )
    if not nouvelle and demande.par is not Demandeur.soi:
        # La demande de l'équipe (un parent qui a écrit) devient la sienne : il la confirme avec son mot de passe.
        demande.par, demande.demandeur_id = Demandeur.soi, compte.id
    await db.commit()
    return demande


async def demander_pour(db: AsyncSession, auteur: Utilisateur, utilisateur_id: UUID, motif: str) -> DemandeValidation:
    """« Effacer le compte » par un collaborateur sans le droit de valider : une demande, que l'équipe décide."""
    compte = await db.get(Utilisateur, utilisateur_id, with_for_update=True)
    if compte is None or compte.role is Role.invite:
        raise Refus("Compte introuvable.", 404)
    if compte.role not in ROLES:
        raise Refus("Un compte de l'équipe se ferme depuis l'écran des collaborateurs.", 422)
    if compte.statut in (StatutCompte.efface, StatutCompte.effacement):
        raise Refus("La suppression de ce compte est déjà engagée.", 409)
    if await _preside(db, compte.id):
        raise Refus(PRESIDENT_EQUIPE, 409)
    demande, _ = await validations.ouvrir(
        db, TypeDemande.suppression, compte.id, par=Demandeur.equipe, demandeur_id=auteur.id, motif=motif
    )
    await db.commit()
    return demande


async def annuler_pour(db: AsyncSession, auteur: Utilisateur, utilisateur_id: UUID, adresse_ip: str | None) -> None:
    """Spec 079 : le collaborateur retire la demande d'effacement qu'il a ouverte, tant qu'elle n'est pas décidée."""
    demande = await validations.en_cours(db, TypeDemande.suppression, utilisateur_id)
    if demande is None:
        raise Refus("Aucune demande d'effacement n'attend de décision pour ce compte.", 409)
    if demande.demandeur_id != auteur.id:
        raise Refus("Seul l'auteur de la demande peut l'annuler.", 403)
    await validations.retirer(db, demande, auteur, adresse_ip)
    await db.commit()


async def ouvrir_delai(db: AsyncSession, compte: Utilisateur, auteur: Utilisateur, adresse_ip: str | None) -> datetime:
    """Demande validée : les 30 jours commencent et tous les appareils sont déconnectés. Le compte ne compte plus nulle
    part (statut `effacement`) ; sa place au classement attend la décision d'un super-administrateur. Ne valide pas la
    transaction."""
    if await _preside(db, compte.id):
        raise Refus(PRESIDENT_EQUIPE, 409)
    await places.retenir(db, utilisateurs=[compte.id])
    compte.statut = StatutCompte.effacement
    compte.effacement_prevu_le = datetime.now(UTC) + DELAI
    await couper_sessions(db, compte.id)
    await recalculer_clubs_du_membre(db, compte.id, "effacement_demande", auteur.id)
    await places.synchroniser(db, utilisateurs=[compte.id])
    journaliser(
        db, "effacement_demande", auteur, cible_type="utilisateur", cible_id=compte.id,
        details={"prevu_le": compte.effacement_prevu_le.isoformat()}, adresse_ip=adresse_ip,
    )  # fmt: skip
    notifier(
        db, compte.id, "suppression_validee", "Ta demande de suppression est acceptée",
        f"Ton compte sera effacé le {compte.effacement_prevu_le:%d/%m/%Y}. D'ici là, tu peux encore le garder depuis"
        " ton espace.", "/mon-espace",
    )  # fmt: skip
    return compte.effacement_prevu_le


async def _statut_avant(db: AsyncSession, utilisateur_id: UUID) -> StatutCompte:
    """Le statut d'avant la suppression validée (spec 079) : un compte suspendu le reste s'il est gardé."""
    effet = await db.scalar(
        select(DemandeValidation.effet)
        .where(
            DemandeValidation.type == TypeDemande.suppression,
            DemandeValidation.utilisateur_id == utilisateur_id,
            DemandeValidation.etat == EtatDemande.validee,
        )
        .order_by(DemandeValidation.decide_le.desc())
        .limit(1)
    )
    if effet and effet.get("statut_avant") == StatutCompte.suspendu.value:
        return StatutCompte.suspendu
    return StatutCompte.actif


async def annuler(db: AsyncSession, utilisateur: Utilisateur, adresse_ip: str) -> None:
    """Retire la demande en cours, ou, demande validée, « Garder mon compte » : tout redevient comme avant."""
    demande = await validations.en_cours(db, TypeDemande.suppression, utilisateur.id)
    if demande is not None:
        if demande.par is not Demandeur.soi:
            # Ouverte par l'équipe, souvent sur la demande écrite d'un parent : elle ne se retire que dans l'admin.
            raise Refus("Cette demande vient de l'équipe nationale : écris-lui si tu veux garder ton compte.", 409)
        await validations.retirer(db, demande, utilisateur, adresse_ip)
        await db.commit()
        return
    compte = await db.get(Utilisateur, utilisateur.id, with_for_update=True, populate_existing=True)
    assert compte is not None
    if compte.statut is not StatutCompte.effacement:
        raise Refus("Aucune suppression de ton compte n'est en cours.", 409)
    compte.statut = await _statut_avant(db, compte.id)
    compte.effacement_prevu_le = None
    if compte.statut is StatutCompte.suspendu:
        await couper_sessions(db, compte.id)
    await recalculer_clubs_du_membre(db, compte.id, "effacement_annule", compte.id)
    await places.synchroniser(db, utilisateurs=[compte.id])
    journaliser(
        db, "effacement_annule", None, cible_type="utilisateur", cible_id=compte.id, adresse_ip=adresse_ip
    )  # fmt: skip
    await db.commit()


async def effacer(
    db: AsyncSession,
    utilisateur_id: UUID,
    *,
    par: Par,
    auteur: Utilisateur | None,
    motif: str | None = None,
    adresse_ip: str | None = None,
) -> None:
    """Efface les données personnelles du compte. Ne valide pas la transaction."""
    compte = await db.get(Utilisateur, utilisateur_id, with_for_update=True, populate_existing=True)
    if compte is None or compte.role is Role.invite:
        raise Refus("Compte introuvable.", 404)
    if compte.role not in ROLES:
        raise Refus("Un compte de l'équipe se ferme depuis l'écran des collaborateurs.", 422)
    if compte.statut is StatutCompte.efface:
        raise Refus("Ce compte est déjà effacé.", 409)
    if await _preside(db, compte.id):
        raise Refus(PRESIDENT_EQUIPE, 409)
    maintenant = datetime.now(UTC)
    await places.retenir(db, utilisateurs=[compte.id])
    # L'effacement tranche : une suppression, un retrait ou un changement d'établissement en attente n'a plus d'objet.
    await validations.rendre_caduques(db, compte.id, (TypeDemande.suppression, *TYPES_DEPART))

    # Les clubs d'abord, tant que les affiliations sont en cours : le club est recalculé sans le membre.
    clubs = await _clore_affiliation(db, compte, auteur, adresse_ip)
    clubs |= set(await clore_rattachements(db, compte.id, MOTIF_RETRAIT, auteur.id if auteur else None, adresse_ip))
    # Rien ne se publie sans auteur connu : ce qui attend la modération est retiré. Un contenu déjà publié dont une
    # modification attend reste en ligne, dans sa version publiée ; seule la modification est abandonnée.
    en_attente = await db.scalars(
        select(Contenu).where(Contenu.auteur_id == compte.id, Contenu.etat == EtatContenu.en_attente).with_for_update()
    )
    for contenu in en_attente.all():
        if contenu.version_publiee_id is None:
            await retirer_definitivement(db, contenu, auteur, adresse_ip)
            continue
        await db.execute(
            update(VersionContenu)
            .where(VersionContenu.id == contenu.version_travail_id, VersionContenu.etat == EtatVersion.soumise)
            .values(etat=EtatVersion.retiree)
        )
        contenu.version_travail_id = None
        contenu.etat = EtatContenu.publie
        contenu.soumis_le = None

    # Une partie en cours se termine, sans points ; les invitations aux événements à venir disparaissent. Les
    # présences passées restent, sans nom : elles comptent dans le bilan du club.
    await db.execute(
        update(TentativeQuiz)
        .where(TentativeQuiz.joueur_id == compte.id, TentativeQuiz.etat == EtatTentative.en_cours)
        .values(etat=EtatTentative.terminee, terminee_le=maintenant, reussie=False, score=0)
    )
    await db.execute(
        delete(ReponseEvenement).where(
            ReponseEvenement.eleve_id == compte.id,
            ReponseEvenement.evenement_id.in_(select(Evenement.id).where(Evenement.debut > maintenant)),
        )
    )
    await couper_sessions(db, compte.id)
    for table in (Notification, LienMotDePasse, CodeConfirmation, CodeSecours, DoubleAuth):
        await db.execute(delete(table).where(table.utilisateur_id == compte.id))

    compte.prenom, compte.nom = PRENOM, NOM
    compte.email = compte.telephone = None
    compte.email_confirme_le = None
    compte.mot_de_passe_provisoire_le = None
    # L'identifiant redevient libre ; le mot de passe ne correspond plus à rien de connu.
    compte.identifiant = f"efface-{secrets.token_hex(6)}"
    compte.mot_de_passe_hash = await hacher(secrets.token_urlsafe(32))
    compte.statut = StatutCompte.efface
    compte.effacement_prevu_le = None
    compte.efface_le = maintenant

    eleve = await db.get(Eleve, compte.id, with_for_update=True)
    if eleve is not None:
        # Une clé hors de l'alphabet des pseudonymes (lettres et chiffres) : elle ne gêne aucun élève.
        eleve.pseudonyme, eleve.pseudonyme_normalise = ANCIEN_MEMBRE, f"~{secrets.token_hex(8)}"
    await db.execute(
        update(FicheEleve)
        .where(FicheEleve.utilisateur_id == compte.id)
        .values(
            numero_adhesion=None, prefecture=None, commune=None, canton=None, sexe=None, date_naissance=None,
            lieu_naissance=None, telephone=None, pere_nom=None, pere_profession=None, pere_telephone=None,
            mere_nom=None, mere_profession=None, mere_telephone=None, responsable_nom=None,
            responsable_telephone=None, reseaux=[], reseau_autre=None,
        )
    )  # fmt: skip
    # Le parcours et les axes de la fiche d'adhésion n'ont aucune valeur d'archive : ils disparaissent.
    for table in (FicheEleveParcours, FicheEleveAxe):
        await db.execute(delete(table).where(table.utilisateur_id == compte.id))
    await db.execute(
        update(Encadreur)
        .where(Encadreur.utilisateur_id == compte.id)
        .values(
            # Une fonction « autre » exige une précision (contrainte de la table) : un texte neutre la remplace.
            fonction_precision=case((Encadreur.fonction == Fonction.autre, "Non précisée"), else_=None),
            discipline=None,
            commune=None,
            # De même, un refus garde toujours un motif.
            motif_refus=case((Encadreur.etat == EtatVerification.refuse, "Compte effacé"), else_=None),
            etablissement_precedent_id=None,
        )
    )
    await db.execute(
        update(Visiteur)
        .where(Visiteur.utilisateur_id == compte.id)
        .values(ville="", region=None, sexe=None, statut=None)
    )
    # Spec 068 : la fiche du championnat garde la place de l'élève, « Ancien membre », sans son contact.
    await db.execute(update(Participant).where(Participant.eleve_id == compte.id).values(contact=None))
    # Les cartes gardent leur numéro (jamais réattribué) mais ne désignent plus personne : « compte supprimé ».
    await db.execute(update(Carte).where(Carte.utilisateur_id == compte.id).values(utilisateur_id=None))
    await db.execute(
        update(Certificat)
        .where(Certificat.utilisateur_id == compte.id, Certificat.etat == EtatCertificat.valide)
        .values(
            etat=EtatCertificat.revoque,
            motif=MOTIF_RETRAIT,
            decide_le=maintenant,
            decide_par=auteur.id if auteur else None,
        )
    )
    await db.execute(
        update(Certificat)
        .where(Certificat.utilisateur_id == compte.id)
        .values(titulaire_prenom=PRENOM, titulaire_nom=NOM, afficher_club=False)
    )
    for figee in (ClassementAnnuel, CandidatCloture):
        await db.execute(
            update(figee).where(figee.utilisateur_id == compte.id).values(pseudonyme=ANCIEN_MEMBRE, club=None)
        )

    await db.flush()
    from app.clubs import activation

    for club_id in sorted(clubs):
        await activation.recalculer(db, club_id, "compte_efface", auteur.id if auteur else None)
    # L'effacement n'attend pas la décision sur le classement : la place reste, signée « Ancien membre », sans club
    # (spec 079).
    await db.execute(
        update(PlaceClassement).where(PlaceClassement.utilisateur_id == compte.id).values(club_fige_id=None)
    )
    await places.synchroniser(db, utilisateurs=[compte.id])
    details: dict[str, str] = {"par": par}
    if motif:
        details["motif"] = motif
    journaliser(
        db, "compte_efface", auteur, cible_type="utilisateur", cible_id=compte.id, details=details,
        adresse_ip=adresse_ip,
    )  # fmt: skip


async def _clore_affiliation(
    db: AsyncSession, compte: Utilisateur, auteur: Utilisateur | None, adresse_ip: str | None
) -> set[UUID]:
    clubs = set()
    adhesions = await db.scalars(
        select(Adhesion).where(Adhesion.eleve_id == compte.id, Adhesion.etat.in_(ADHESION_EN_COURS)).with_for_update()
    )
    for adhesion in adhesions.all():
        adhesion.etat = EtatAdhesion.retiree
        adhesion.retire_le = datetime.now(UTC)
        adhesion.retire_par = auteur.id if auteur else None
        adhesion.motif_retrait = MOTIF_RETRAIT
        poste = await liberer_poste(db, adhesion.id, auteur.id if auteur else None)
        journaliser(
            db, "adhesion_retiree", auteur, cible_type="adhesion", cible_id=adhesion.id,
            details={"club_id": str(adhesion.club_id), "par": "effacement", "poste_libere": poste},
            adresse_ip=adresse_ip,
        )  # fmt: skip
        clubs.add(adhesion.club_id)
    return clubs


async def effacer_par_lequipe(db: AsyncSession, auteur: Utilisateur, utilisateur_id: UUID, motif: str, ip: str) -> None:
    await effacer(db, utilisateur_id, par="equipe", auteur=auteur, motif=motif, adresse_ip=ip)
    await db.commit()


async def effacer_les_echus(db: AsyncSession) -> tuple[int, int]:
    """La tâche quotidienne : efface les comptes dont le délai est passé, un par transaction. Un compte qui échoue
    n'arrête pas les autres ; il sera retenté le lendemain. Renvoie (effacés, échecs). Relancée, elle ne fait rien de
    plus."""
    echus = list(
        await db.scalars(
            select(Utilisateur.id)
            .where(Utilisateur.statut == StatutCompte.effacement, Utilisateur.effacement_prevu_le <= datetime.now(UTC))
            .order_by(Utilisateur.effacement_prevu_le)
        )
    )
    effaces = echecs = 0
    for utilisateur_id in echus:
        try:
            compte = await db.get(Utilisateur, utilisateur_id, with_for_update=True, populate_existing=True)
            # Gardé entre-temps : la demande n'existe plus.
            if compte is None or compte.statut is not StatutCompte.effacement:
                await db.rollback()
                continue
            await effacer(db, utilisateur_id, par="tache", auteur=None)
            await db.commit()
            effaces += 1
        except Exception:  # noqa: BLE001 — un compte en échec ne bloque pas les autres ; l'erreur est journalisée.
            await db.rollback()
            echecs += 1
            journal.exception("Effacement du compte %s impossible", utilisateur_id)
    return effaces, echecs


async def _principal() -> int:
    from app.db import SessionLocal

    async with SessionLocal() as db:
        effaces, echecs = await effacer_les_echus(db)
    print(f"Comptes effacés : {effaces} ; échecs : {echecs}")
    # Un code non nul signale l'échec à cron, qui prévient par courriel.
    return 1 if echecs else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(_principal()))
