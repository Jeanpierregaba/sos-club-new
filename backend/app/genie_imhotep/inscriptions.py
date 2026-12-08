"""Inscriptions des clubs au championnat (spec 068) : la fiche de l'encadrant, puis la validation par l'équipe.

Une fiche par club et par édition, que tous les encadrants rattachés modifient (contrôle de version). Les élèves et les
encadrants sont choisis dans le club : leurs nom, prénoms et classe se relisent toujours depuis leur compte. Données
de mineurs : lues seulement par les encadrants du club et les collaborateurs habilités de leur périmètre ; le journal
ne garde que des identifiants et des nombres.
"""

import csv
import io
import logging
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import ColumnElement, Select, delete, select, true
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.dependances import Acces
from app.admin.exports import neutraliser
from app.admin.journal import journaliser
from app.clubs.models import CLUB_EN_SERVICE, Adhesion, Club, EtatAdhesion
from app.clubs.mon_club_sante import club_de_l_encadreur
from app.clubs.requetes import encadreurs_actifs
from app.comptes.inscription import Refus
from app.comptes.models import StatutCompte, Utilisateur
from app.courriel import envoi as courriel
from app.courriel import messages
from app.courriel.gabarit import Courriel, Section
from app.eleves.models import Eleve
from app.genie_imhotep import editions
from app.genie_imhotep.models import (
    Bloc,
    Edition,
    EncadrantInscrit,
    EtatInscriptionGenie,
    Inscription,
    Participant,
    Qualification,
    Rencontre,
)
from app.genie_imhotep.schemas import (
    ClubGenie,
    DecisionGenieEntree,
    EncadrantGenie,
    EncadrantGenieChoix,
    EnvoiGenieEntree,
    FicheGenie,
    FicheGenieEntree,
    InscriptionGenieAdmin,
    InscriptionGenieResume,
    InscriptionsGenieAdmin,
    MembreGenieChoix,
    ParticipantGenie,
    RenvoiGenieEntree,
    VueGenieClub,
)
from app.notifications.service import notifier
from app.referentiel.models import Dre, Etablissement, Iesg

TITULAIRES = 6
REMPLACANTS_MAX = 6
ENCADRANTS_MAX = 3
logger = logging.getLogger(__name__)

LIEN_CLUB = "/mon-club/genie-imhotep"
ANCIEN_MEMBRE = "Ancien membre"

CLUB_INACTIF = "Ton club doit être actif pour s'inscrire au championnat."
SANS_EDITION = "Aucune édition du championnat n'est prévue pour l'instant."
FERMEES = "Les inscriptions au championnat ne sont pas ouvertes."
CHANGEE = "L'inscription a changé : recharge la page."
INTROUVABLE = "Cette inscription n'existe pas."
DEJA_INSCRIT = "Un de ces élèves est déjà inscrit par un autre club pour cette édition."

_TELEPHONE = re.compile(r"^\+?[0-9][0-9 .-]{5,24}$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# Lecture -------------------------------------------------------------------------------------------------------


async def infos_club(db: AsyncSession, club_id: UUID) -> ClubGenie:
    ligne = (
        await db.execute(
            select(Club.id, Club.nom, Etablissement.nom, Etablissement.prefecture, Etablissement.localite, Dre.nom)
            .join(Etablissement, Etablissement.id == Club.etablissement_id)
            .join(Iesg, Iesg.id == Etablissement.iesg_id)
            .join(Dre, Dre.code == Iesg.dre_code)
            .where(Club.id == club_id)
        )
    ).one()
    return ClubGenie(
        id=ligne[0], nom=ligne[1], etablissement=ligne[2], prefecture=ligne[3], localite=ligne[4], dre=ligne[5]
    )


async def dre_du_club(db: AsyncSession, club_id: UUID) -> str:
    code = await db.scalar(
        select(Iesg.dre_code)
        .join(Etablissement, Etablissement.iesg_id == Iesg.id)
        .join(Club, Club.etablissement_id == Etablissement.id)
        .where(Club.id == club_id)
    )
    return str(code)


def _membres_actifs(club_id: UUID | ColumnElement[UUID]) -> Select[tuple[UUID]]:
    return select(Adhesion.eleve_id).where(Adhesion.club_id == club_id, Adhesion.etat == EtatAdhesion.active)


async def _membres(db: AsyncSession, club_id: UUID) -> list[MembreGenieChoix]:
    lignes = await db.execute(
        select(Utilisateur.id, Utilisateur.nom, Utilisateur.prenom, Eleve.classe, Eleve.pseudonyme)
        .join(Eleve, Eleve.utilisateur_id == Utilisateur.id)
        .where(Utilisateur.id.in_(_membres_actifs(club_id)), Utilisateur.statut == StatutCompte.actif)
        .order_by(Utilisateur.nom, Utilisateur.prenom)
    )
    return [
        MembreGenieChoix(eleve_id=i, nom=nom, prenoms=prenom, classe=classe.value, pseudonyme=pseudo)
        for i, nom, prenom, classe, pseudo in lignes
    ]


async def _encadrants(db: AsyncSession, club_id: UUID) -> list[EncadrantGenieChoix]:
    lignes = await db.execute(
        select(Utilisateur.id, Utilisateur.nom, Utilisateur.prenom, Utilisateur.telephone)
        .where(Utilisateur.id.in_(encadreurs_actifs(club_id)))
        .order_by(Utilisateur.nom, Utilisateur.prenom)
    )
    return [EncadrantGenieChoix(encadreur_id=i, nom=n, prenoms=p, telephone=t) for i, n, p, t in lignes]


@dataclass
class _Contenu:
    titulaires: list[ParticipantGenie]
    remplacants: list[ParticipantGenie]
    encadrants: list[EncadrantGenie]

    @property
    def signalements(self) -> int:
        return sum(not p.membre for p in self.titulaires + self.remplacants) + sum(
            not e.rattache for e in self.encadrants
        )


async def _contenu(db: AsyncSession, inscription: Inscription) -> _Contenu:
    membres = set((await db.scalars(_membres_actifs(inscription.club_id))).all())
    lignes = await db.execute(
        select(Participant, Utilisateur, Eleve)
        .join(Utilisateur, Utilisateur.id == Participant.eleve_id)
        .outerjoin(Eleve, Eleve.utilisateur_id == Participant.eleve_id)
        .where(Participant.inscription_id == inscription.id)
        .order_by(Participant.bloc, Participant.rang)
    )
    blocs: dict[Bloc, list[ParticipantGenie]] = {Bloc.titulaire: [], Bloc.remplacant: []}
    for participant, compte, eleve in lignes:
        efface = compte.efface_le is not None
        blocs[participant.bloc].append(
            ParticipantGenie(
                eleve_id=participant.eleve_id,
                nom=ANCIEN_MEMBRE if efface else compte.nom,
                prenoms="" if efface else compte.prenom,
                classe=None if efface or eleve is None else eleve.classe.value,
                pseudonyme=None if efface or eleve is None else eleve.pseudonyme,
                contact=None if efface else participant.contact,
                membre=participant.eleve_id in membres and not efface,
            )
        )
    actifs = set((await db.scalars(encadreurs_actifs(inscription.club_id))).all())
    encadrants = await db.execute(
        select(EncadrantInscrit.encadreur_id, Utilisateur)
        .join(Utilisateur, Utilisateur.id == EncadrantInscrit.encadreur_id)
        .where(EncadrantInscrit.inscription_id == inscription.id)
        .order_by(EncadrantInscrit.rang)
    )
    return _Contenu(
        blocs[Bloc.titulaire],
        blocs[Bloc.remplacant],
        [
            EncadrantGenie(encadreur_id=i, nom=u.nom, prenoms=u.prenom, telephone=u.telephone, rattache=i in actifs)
            for i, u in encadrants
        ],
    )


async def _fiche(db: AsyncSession, inscription: Inscription, contenu: _Contenu | None = None) -> FicheGenie:
    contenu = contenu or await _contenu(db, inscription)
    auteur = await db.get(Utilisateur, inscription.envoyee_par) if inscription.envoyee_par else None
    return FicheGenie(
        id=inscription.id,
        etat=inscription.etat,
        version=inscription.version,
        commune=inscription.commune,
        chef_nom=inscription.chef_nom,
        chef_prenom=inscription.chef_prenom,
        chef_telephone=inscription.chef_telephone,
        chef_email=inscription.chef_email,
        titulaires=contenu.titulaires,
        remplacants=contenu.remplacants,
        encadrants=contenu.encadrants,
        attestee_le=inscription.attestee_le,
        envoyee_le=inscription.envoyee_le,
        envoyee_par=f"{auteur.prenom} {auteur.nom}" if auteur else None,
        decide_le=inscription.decide_le,
        motif=inscription.motif,
    )


# Encadrant -----------------------------------------------------------------------------------------------------


async def _club(db: AsyncSession, utilisateur: Utilisateur, *, verrouiller: bool = False) -> Club:
    """Le club de l'encadrant rattaché ; 403 pour un autre profil, 404 sans club en service."""
    club = await club_de_l_encadreur(db, utilisateur, verrouiller=verrouiller)
    if club.etat not in CLUB_EN_SERVICE:
        raise Refus(CLUB_INACTIF, 404)
    return club


async def _inscription_du_club(
    db: AsyncSession, edition_id: UUID, club_id: UUID, *, verrouiller: bool = False
) -> Inscription | None:
    requete = select(Inscription).where(Inscription.edition_id == edition_id, Inscription.club_id == club_id)
    if verrouiller:
        requete = requete.with_for_update()
    return await db.scalar(requete)


async def a_des_resultats(db: AsyncSession, inscription: Inscription) -> bool:
    """Le club a déjà joué ou s'est qualifié : sa fiche ne change plus, sinon ses résultats perdraient leur base (un
    club joue seulement avec une inscription validée). L'appelant tient le verrou de l'édition, comme la saisie des
    résultats : une rencontre ne s'écrit pas pendant qu'une fiche change d'état."""
    du_club = (Rencontre.club_a_id == inscription.club_id) | (Rencontre.club_b_id == inscription.club_id)
    return bool(
        await db.scalar(select(Rencontre.id).where(Rencontre.edition_id == inscription.edition_id, du_club).limit(1))
        or await db.scalar(
            select(Qualification.id)
            .where(Qualification.edition_id == inscription.edition_id, Qualification.club_id == inscription.club_id)
            .limit(1)
        )
    )


def modifiable(edition: Edition, inscription: Inscription | None) -> bool:
    """Pendant les inscriptions ; après la clôture, seulement pour corriger un renvoi de l'équipe."""
    if edition.close_le is not None:
        return False
    return editions.ouverte(edition) or (
        inscription is not None and inscription.etat is EtatInscriptionGenie.a_corriger
    )


async def vue(db: AsyncSession, utilisateur: Utilisateur, club: Club | None = None) -> VueGenieClub:
    club = club or await _club(db, utilisateur)
    edition = await editions.courante(db)
    inscription = await _inscription_du_club(db, edition.id, club.id) if edition else None
    return VueGenieClub(
        edition=editions.vue_club(edition) if edition else None,
        modifiable=edition is not None and modifiable(edition, inscription),
        club=await infos_club(db, club.id),
        inscription=await _fiche(db, inscription) if inscription else None,
        membres=await _membres(db, club.id),
        encadrants=await _encadrants(db, club.id),
    )


async def _deja_la(db: AsyncSession, inscription: Inscription | None) -> tuple[set[UUID], set[UUID]]:
    """Les élèves et les encadrants déjà sur la fiche : un départ du club est signalé, pas bloquant pour le reste."""
    if inscription is None:
        return set(), set()
    eleves = (await db.scalars(select(Participant.eleve_id).where(Participant.inscription_id == inscription.id))).all()
    encadrants = (
        await db.scalars(select(EncadrantInscrit.encadreur_id).where(EncadrantInscrit.inscription_id == inscription.id))
    ).all()
    return set(eleves), set(encadrants)


async def _verifier(
    db: AsyncSession, club: Club, edition: Edition, inscription: Inscription | None, entree: FicheGenieEntree
) -> None:
    titulaires = [p.eleve_id for p in entree.titulaires]
    remplacants = [p.eleve_id for p in entree.remplacants]
    if len(titulaires) > TITULAIRES:
        raise Refus(f"La fiche compte {TITULAIRES} titulaires au plus.")
    if len(remplacants) > REMPLACANTS_MAX:
        raise Refus(f"La fiche compte {REMPLACANTS_MAX} remplaçants au plus.")
    if len(entree.encadrants) > ENCADRANTS_MAX:
        raise Refus(f"La fiche compte {ENCADRANTS_MAX} encadrants au plus.")
    if set(titulaires) & set(remplacants):
        raise Refus("Un élève ne peut pas être à la fois titulaire et remplaçant.")
    if len(set(titulaires)) < len(titulaires) or len(set(remplacants)) < len(remplacants):
        raise Refus("Un élève figure deux fois sur la fiche.")
    if len(set(entree.encadrants)) < len(entree.encadrants):
        raise Refus("Un encadrant figure deux fois sur la fiche.")

    eleves_la, encadrants_la = await _deja_la(db, inscription)
    membres = set((await db.scalars(_membres_actifs(club.id))).all())
    if not set(titulaires + remplacants) <= membres | eleves_la:
        raise Refus("Chaque élève doit être membre du club.")
    actifs = set((await db.scalars(encadreurs_actifs(club.id))).all())
    if not set(entree.encadrants) <= actifs | encadrants_la:
        raise Refus("Chaque encadrant doit être rattaché au club.")
    if titulaires + remplacants and await db.scalar(
        select(Participant.id).where(
            Participant.edition_id == edition.id,
            Participant.eleve_id.in_(titulaires + remplacants),
            Participant.inscription_id != inscription.id if inscription else true(),
        )
    ):
        raise Refus(DEJA_INSCRIT)

    for participant in entree.titulaires + entree.remplacants:
        if participant.contact and not _TELEPHONE.match(participant.contact):
            raise Refus("Le contact d'un élève est un numéro de téléphone.")
    if entree.chef_telephone and not _TELEPHONE.match(entree.chef_telephone):
        raise Refus("Le contact du chef d'établissement est un numéro de téléphone.")
    if entree.chef_email and not _EMAIL.match(entree.chef_email):
        raise Refus("L'e-mail du chef d'établissement n'est pas valide.")


def _verifier_complete(inscription: Inscription, contenu: _Contenu) -> None:
    """Ce qu'il faut pour envoyer : la fiche papier entière, sans personne parti du club."""
    if len(contenu.titulaires) != TITULAIRES:
        raise Refus(f"Il faut {TITULAIRES} titulaires membres du club.")
    if not contenu.encadrants:
        raise Refus("Choisis au moins un encadrant du club.")
    if not all((inscription.commune, inscription.chef_nom, inscription.chef_prenom, inscription.chef_telephone)):
        raise Refus("Indique la commune et le chef d'établissement : nom, prénom et contact.")
    if contenu.signalements:
        raise Refus("Un élève ou un encadrant de la fiche a quitté le club : remplace-le avant d'envoyer.")


def _vide(valeur: str | None) -> str | None:
    return valeur or None


async def enregistrer(db: AsyncSession, utilisateur: Utilisateur, entree: FicheGenieEntree, ip: str) -> VueGenieClub:
    club = await _club(db, utilisateur, verrouiller=True)
    edition = await editions.courante(db)
    if edition is None:
        raise Refus(SANS_EDITION, 409)
    inscription = await _inscription_du_club(db, edition.id, club.id, verrouiller=True)
    if not modifiable(edition, inscription):
        raise Refus(FERMEES, 409)
    if (inscription is None) != (entree.version is None) or (inscription and inscription.version != entree.version):
        raise Refus(CHANGEE, 409)
    if inscription is not None:
        await editions.lire(db, edition.id, verrouiller=True)
    if inscription is not None and await a_des_resultats(db, inscription):
        raise Refus("Ton club a déjà joué : sa fiche ne change plus.", 409)
    await _verifier(db, club, edition, inscription, entree)

    if inscription is None:
        inscription = Inscription(edition_id=edition.id, club_id=club.id, cree_par=utilisateur.id)
        db.add(inscription)
    inscription.commune = _vide(entree.commune)
    inscription.chef_nom = _vide(entree.chef_nom)
    inscription.chef_prenom = _vide(entree.chef_prenom)
    inscription.chef_telephone = _vide(entree.chef_telephone)
    inscription.chef_email = _vide(entree.chef_email)
    # Même sans changement de ces champs, la fiche change de version : ses participants ont pu changer.
    inscription.modifie_le = datetime.now(UTC)
    try:
        await db.flush()
        await db.execute(delete(Participant).where(Participant.inscription_id == inscription.id))
        await db.execute(delete(EncadrantInscrit).where(EncadrantInscrit.inscription_id == inscription.id))
        for bloc, liste in ((Bloc.titulaire, entree.titulaires), (Bloc.remplacant, entree.remplacants)):
            db.add_all(
                Participant(
                    inscription_id=inscription.id,
                    edition_id=edition.id,
                    eleve_id=p.eleve_id,
                    bloc=bloc,
                    rang=rang,
                    contact=_vide(p.contact),
                )
                for rang, p in enumerate(liste, start=1)
            )
        db.add_all(
            EncadrantInscrit(inscription_id=inscription.id, encadreur_id=e, rang=rang)
            for rang, e in enumerate(entree.encadrants, start=1)
        )
        await db.flush()
    except IntegrityError:
        # Un autre club vient d'inscrire l'un de ces élèves.
        await db.rollback()
        raise Refus(DEJA_INSCRIT) from None

    avant = inscription.etat
    recapitulatifs: list[tuple[str, Courriel]] = []
    if avant in (EtatInscriptionGenie.envoyee, EtatInscriptionGenie.validee):
        # Une inscription envoyée qui change repart en validation : elle doit rester complète. C'est un nouvel envoi,
        # les encadrants inscrits reçoivent le récapitulatif à jour (spec 071).
        contenu = await _contenu(db, inscription)
        _verifier_complete(inscription, contenu)
        _envoyer(inscription, utilisateur)
        await _journal_envoi(db, utilisateur, inscription, contenu, avant, ip)
        recapitulatifs = await _recapitulatifs(db, edition.numero, inscription, contenu, utilisateur)
    await db.commit()
    await _envoyer_recapitulatifs(recapitulatifs)
    return await vue(db, utilisateur, club)


def _envoyer(inscription: Inscription, utilisateur: Utilisateur) -> None:
    maintenant = datetime.now(UTC)
    inscription.etat = EtatInscriptionGenie.envoyee
    inscription.envoyee_le = maintenant
    inscription.envoyee_par = utilisateur.id
    inscription.motif = None
    inscription.decide_le = None
    inscription.decide_par = None


async def _journal_envoi(
    db: AsyncSession,
    utilisateur: Utilisateur,
    inscription: Inscription,
    contenu: _Contenu,
    avant: EtatInscriptionGenie,
    ip: str,
) -> None:
    journaliser(
        db, "genie_inscription_envoyee", utilisateur, cible_type="genie_inscription", cible_id=inscription.id,
        perimetre=await dre_du_club(db, inscription.club_id),
        details={
            "club_id": str(inscription.club_id), "etat_avant": avant.value, "titulaires": len(contenu.titulaires),
            "remplacants": len(contenu.remplacants), "encadrants": len(contenu.encadrants),
        },
        adresse_ip=ip,
    )  # fmt: skip


async def envoyer(db: AsyncSession, utilisateur: Utilisateur, entree: EnvoiGenieEntree, ip: str) -> VueGenieClub:
    club = await _club(db, utilisateur, verrouiller=True)
    edition = await editions.courante(db)
    inscription = await _inscription_du_club(db, edition.id, club.id, verrouiller=True) if edition else None
    if edition is None or inscription is None:
        raise Refus("Enregistre d'abord la fiche de ton club.", 409)
    if not modifiable(edition, inscription):
        raise Refus(FERMEES, 409)
    if inscription.version != entree.version:
        raise Refus(CHANGEE, 409)
    if inscription.etat is EtatInscriptionGenie.validee:
        raise Refus("L'inscription de ton club est déjà validée.", 409)
    if not entree.attestation:
        raise Refus("Coche l'attestation pour envoyer l'inscription.")
    contenu = await _contenu(db, inscription)
    _verifier_complete(inscription, contenu)
    avant = inscription.etat
    _envoyer(inscription, utilisateur)
    inscription.attestee_le = inscription.envoyee_le
    await _journal_envoi(db, utilisateur, inscription, contenu, avant, ip)
    # Composés avant la validation : le récapitulatif montre exactement l'état envoyé.
    recapitulatifs = await _recapitulatifs(db, edition.numero, inscription, contenu, utilisateur)
    await db.commit()
    await _envoyer_recapitulatifs(recapitulatifs)
    return await vue(db, utilisateur, club)


def _classe(classe: str) -> str:
    return "Terminale" if classe == "tle" else classe


def _sections(club: ClubGenie, inscription: Inscription, contenu: _Contenu, auteur: Utilisateur) -> list[Section]:
    """Spec 071 : la fiche telle qu'envoyée, contacts compris (décision 3). Les heures sont celles de Lomé (UTC)."""

    def eleve(rang: int, p: ParticipantGenie) -> str:
        details = [x for x in (p.classe and _classe(p.classe), p.contact and f"contact {p.contact}") if x]
        nom = " ".join(x for x in (p.prenoms, p.nom) if x)
        return f"{rang}. {nom}" + (f" ({', '.join(details)})" if details else "")

    chef = " ".join(x for x in (inscription.chef_prenom, inscription.chef_nom) if x) or "—"
    envoyee = inscription.envoyee_le.strftime("%d/%m/%Y à %H:%M") if inscription.envoyee_le else "—"
    return [
        (
            "Le club",
            [
                f"Club : {club.nom}",
                f"Établissement : {club.etablissement}",
                f"DRE : {club.dre}",
                f"Commune : {inscription.commune or '—'}",
                f"Envoyée le {envoyee} par {auteur.prenom} {auteur.nom}",
            ],
        ),
        (
            "Chef d'établissement",
            [chef, f"Téléphone : {inscription.chef_telephone or '—'}", f"E-mail : {inscription.chef_email or '—'}"],
        ),
        ("Titulaires", [eleve(i, p) for i, p in enumerate(contenu.titulaires, start=1)]),
        ("Remplaçants", [eleve(i, p) for i, p in enumerate(contenu.remplacants, start=1)]),
        (
            "Encadrants",
            [f"{e.prenoms} {e.nom}" + (f" ({e.telephone})" if e.telephone else "") for e in contenu.encadrants],
        ),
    ]


async def _recapitulatifs(
    db: AsyncSession, edition: int, inscription: Inscription, contenu: _Contenu, auteur: Utilisateur
) -> list[tuple[str, Courriel]]:
    """Un récapitulatif par encadrant inscrit sur la fiche qui a une adresse e-mail."""
    club = await infos_club(db, inscription.club_id)
    sections = _sections(club, inscription, contenu, auteur)
    destinataires = await db.execute(
        select(Utilisateur.prenom, Utilisateur.email)
        .join(EncadrantInscrit, EncadrantInscrit.encadreur_id == Utilisateur.id)
        .where(EncadrantInscrit.inscription_id == inscription.id, Utilisateur.email.is_not(None))
        .order_by(EncadrantInscrit.rang)
    )
    return [
        (email, messages.genie_inscription_envoyee(prenom, edition, club.nom, sections, LIEN_CLUB))
        for prenom, email in destinataires.all()
    ]


async def _envoyer_recapitulatifs(recapitulatifs: list[tuple[str, Courriel]]) -> None:
    """Après la validation : un e-mail qui ne part pas n'annule pas l'envoi, ni les e-mails des autres. Le journal
    ne garde ni l'adresse ni le contenu."""
    for email, message in recapitulatifs:
        try:
            await courriel.envoyer(email, message.sujet, message.texte, html=message.html)
        except courriel.EnvoiImpossible:
            logger.warning("Récapitulatif du championnat non envoyé à un encadrant.")
        except Exception:
            logger.exception("Récapitulatif du championnat en échec pour un encadrant.")


# Côté équipe ---------------------------------------------------------------------------------------------------


async def _visible(db: AsyncSession, acces: Acces, inscription_id: UUID, *, verrouiller: bool = False) -> Inscription:
    """Une inscription envoyée d'un club du périmètre ; sinon, elle n'existe pas."""
    requete = select(Inscription).where(
        Inscription.id == inscription_id,
        Inscription.etat != EtatInscriptionGenie.brouillon,
        editions.filtre_perimetre(acces),
    )
    if verrouiller:
        requete = requete.with_for_update()
    inscription = await db.scalar(requete)
    if inscription is None:
        raise Refus(INTROUVABLE, 404)
    return inscription


async def liste(db: AsyncSession, acces: Acces, edition_id: UUID) -> InscriptionsGenieAdmin:
    await editions.lire(db, edition_id)
    inscriptions = (
        await db.scalars(
            select(Inscription)
            .join(Club, Club.id == Inscription.club_id)
            .where(
                Inscription.edition_id == edition_id,
                Inscription.etat != EtatInscriptionGenie.brouillon,
                editions.filtre_perimetre(acces),
            )
            .order_by(Club.nom)
        )
    ).all()
    resumes = []
    for inscription in inscriptions:
        contenu = await _contenu(db, inscription)
        club = await infos_club(db, inscription.club_id)
        resumes.append(
            InscriptionGenieResume(
                id=inscription.id,
                club_id=club.id,
                club=club.nom,
                etablissement=club.etablissement,
                dre=club.dre,
                etat=inscription.etat,
                titulaires=len(contenu.titulaires),
                remplacants=len(contenu.remplacants),
                encadrants=len(contenu.encadrants),
                envoyee_le=inscription.envoyee_le,
                signalements=contenu.signalements,
            )
        )
    return InscriptionsGenieAdmin(inscriptions=resumes)


async def _vue_admin(db: AsyncSession, inscription: Inscription) -> InscriptionGenieAdmin:
    contenu = await _contenu(db, inscription)
    fiche = await _fiche(db, inscription, contenu)
    return InscriptionGenieAdmin(
        **fiche.model_dump(),
        edition_id=inscription.edition_id,
        club=await infos_club(db, inscription.club_id),
        signalements=contenu.signalements,
    )


async def detail(db: AsyncSession, acces: Acces, inscription_id: UUID) -> InscriptionGenieAdmin:
    return await _vue_admin(db, await _visible(db, acces, inscription_id))


async def _a_decider(
    db: AsyncSession, acces: Acces, inscription_id: UUID, version: int, etats: tuple[EtatInscriptionGenie, ...]
) -> tuple[Inscription, Edition]:
    inscription = await _visible(db, acces, inscription_id, verrouiller=True)
    edition = await editions.lire(db, inscription.edition_id)
    if edition.close_le is not None:
        raise Refus(editions.CLOSE, 409)
    if inscription.version != version:
        raise Refus(CHANGEE, 409)
    if inscription.etat not in etats:
        raise Refus("Cette inscription n'attend pas cette décision.", 409)
    return inscription, edition


async def _prevenir(db: AsyncSession, inscription: Inscription, titre: str, message: str, type_: str) -> None:
    for encadreur_id in (await db.scalars(encadreurs_actifs(inscription.club_id))).all():
        notifier(db, encadreur_id, type_, titre, message, LIEN_CLUB)


async def valider(
    db: AsyncSession, acces: Acces, inscription_id: UUID, entree: DecisionGenieEntree, ip: str
) -> InscriptionGenieAdmin:
    inscription, edition = await _a_decider(db, acces, inscription_id, entree.version, (EtatInscriptionGenie.envoyee,))
    inscription.etat = EtatInscriptionGenie.validee
    inscription.decide_le = datetime.now(UTC)
    inscription.decide_par = acces.utilisateur.id
    await _prevenir(
        db, inscription, "Inscription au Championnat Génie Imhotep validée",
        f"L'inscription de ton club à la {edition.numero}e édition est validée.", "genie_inscription_validee",
    )  # fmt: skip
    journaliser(
        db, "genie_inscription_validee", acces.utilisateur, cible_type="genie_inscription", cible_id=inscription.id,
        perimetre=await dre_du_club(db, inscription.club_id), details={"club_id": str(inscription.club_id)},
        adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
    return await _vue_admin(db, inscription)


async def renvoyer(
    db: AsyncSession, acces: Acces, inscription_id: UUID, entree: RenvoiGenieEntree, ip: str
) -> InscriptionGenieAdmin:
    inscription, edition = await _a_decider(
        db, acces, inscription_id, entree.version, (EtatInscriptionGenie.envoyee, EtatInscriptionGenie.validee)
    )
    await editions.lire(db, edition.id, verrouiller=True)
    if await a_des_resultats(db, inscription):
        raise Refus("Ce club a déjà des résultats : retire-les avant de renvoyer sa fiche.", 409)
    avant = inscription.etat
    inscription.etat = EtatInscriptionGenie.a_corriger
    inscription.motif = entree.motif
    inscription.decide_le = datetime.now(UTC)
    inscription.decide_par = acces.utilisateur.id
    await _prevenir(
        db, inscription, "Inscription au Championnat Génie Imhotep à corriger",
        f"{edition.numero}e édition : {entree.motif}", "genie_inscription_renvoyee",
    )  # fmt: skip
    journaliser(
        db, "genie_inscription_renvoyee", acces.utilisateur, cible_type="genie_inscription", cible_id=inscription.id,
        perimetre=await dre_du_club(db, inscription.club_id),
        details={"club_id": str(inscription.club_id), "etat_avant": avant.value}, adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
    return await _vue_admin(db, inscription)


ENTETES = [
    "Édition", "Club", "Établissement", "DRE", "Préfecture", "Commune", "État de l'inscription", "Envoyée le",
    "Chef d'établissement", "Contact du chef", "E-mail du chef", "Bloc", "Rang", "Nom", "Prénoms", "Classe",
    "Contact", "Membre du club", "Encadrants",
]  # fmt: skip
ETATS = {
    EtatInscriptionGenie.envoyee: "Envoyée",
    EtatInscriptionGenie.validee: "Validée",
    EtatInscriptionGenie.a_corriger: "À corriger",
    EtatInscriptionGenie.brouillon: "Brouillon",
}


async def exporter_csv(db: AsyncSession, acces: Acces, edition_id: UUID, ip: str) -> bytes:
    edition = await editions.lire(db, edition_id)
    inscriptions = (
        await db.scalars(
            select(Inscription)
            .join(Club, Club.id == Inscription.club_id)
            .where(
                Inscription.edition_id == edition_id,
                Inscription.etat != EtatInscriptionGenie.brouillon,
                editions.filtre_perimetre(acces),
            )
            .order_by(Club.nom)
        )
    ).all()
    tampon = io.StringIO()
    ecrivain = csv.writer(tampon, delimiter=";")
    ecrivain.writerow(ENTETES)
    lignes = 0
    for inscription in inscriptions:
        club = await infos_club(db, inscription.club_id)
        contenu = await _contenu(db, inscription)
        encadrants = ", ".join(
            f"{e.prenoms} {e.nom}" + (f" ({e.telephone})" if e.telephone else "") for e in contenu.encadrants
        )
        chef = " ".join(x for x in (inscription.chef_prenom, inscription.chef_nom) if x)
        for bloc, participants in (("Titulaire", contenu.titulaires), ("Remplaçant", contenu.remplacants)):
            for rang, p in enumerate(participants, start=1):
                cellules = [
                    f"{edition.numero}e ({edition.annee_scolaire})", club.nom, club.etablissement, club.dre,
                    club.prefecture or "", inscription.commune or "", ETATS[inscription.etat],
                    inscription.envoyee_le.strftime("%d/%m/%Y") if inscription.envoyee_le else "", chef,
                    inscription.chef_telephone or "", inscription.chef_email or "", bloc, rang, p.nom, p.prenoms,
                    p.classe or "", p.contact or "", "Oui" if p.membre else "Non", encadrants,
                ]  # fmt: skip
                ecrivain.writerow([neutraliser(c) if isinstance(c, str) else c for c in cellules])
                lignes += 1
    journaliser(
        db, "genie_export", acces.utilisateur, cible_type="genie_edition", cible_id=edition.id,
        perimetre=acces.collaborateur.perimetre_dre or "national",
        details={"numero": edition.numero, "inscriptions": len(inscriptions), "lignes": lignes}, adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
    return ("﻿" + tampon.getvalue()).encode()
