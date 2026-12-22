"""Annuaire des inscrits (CDC admin, 4.1 et 12B.1), filtrable par profil, statut, date, DRE et club."""

from typing import Any
from uuid import UUID

from sqlalchemy import Select, String, and_, case, cast, false, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.dependances import Acces
from app.admin.journal import journaliser
from app.admin.models import JournalAudit
from app.admin.schemas import (
    ClubDuFiltre,
    ClubInscrit,
    EvenementJournal,
    FiltresInscrits,
    Inscrit,
    InscritDetail,
    PageInscrits,
    ProfilEleveAdmin,
    ProfilEncadreurAdmin,
)
from app.cartes.administration import carte_admin
from app.clubs.affiliations import recalculer_clubs_du_membre
from app.clubs.models import CLUB_VIVANT, Adhesion, Club, EtatAdhesion, EtatClub, EtatRattachement, Rattachement
from app.comptes.inscription import etablissement_rattache
from app.comptes.models import Role, StatutCompte, Utilisateur
from app.comptes.service import couper_sessions
from app.eleves.models import Eleve
from app.encadreurs.models import Encadreur
from app.moderation.models import Contenu
from app.points import places
from app.points import service as points
from app.referentiel.models import Etablissement, Iesg
from app.validations import service as validations
from app.validations.models import TypeDemande

HISTORIQUE = [
    "inscrit_suspendu",
    "inscrit_reactive",
    "inscription_eleve",
    "profil_eleve_modifie",
    "profil_modifie_par_equipe",
    "pseudonyme_impose",
    "mot_de_passe_change",
    "mot_de_passe_reinitialise",
    "inscription_encadreur",
    "profil_encadreur_modifie",
    "encadreur_change_etablissement",
    "encadreur_active",
    "encadreur_refuse",
    "encadreur_redemande",
    "demande_club",
    "club_active",
    "club_refuse",
    "club_redemande",
    "club_passation_proposee",
    "club_passation",
    "club_passation_refusee",
    "club_passation_annulee",
    "club_poste_attribue",
    "club_poste_retire",
    # Ses articles (spec 023) : soumission, retrait et décisions.
    "article_soumis",
    "article_retire",
    "article_approuve",
    "article_a_corriger",
    "article_refuse",
    "article_depublie",
    "article_republie",
]


class Introuvable(Exception):
    pass


# Spec 063 : un compte effacé ne se modifie plus, il ne désigne plus personne.
EFFACE = "Ce compte a été effacé : il ne peut plus être modifié."


class Refus(Exception):
    pass


def requete_filtree(filtres: FiltresInscrits) -> Select[tuple[Utilisateur]]:
    # Les joueurs sans compte (spec 031) ne sont pas des inscrits.
    requete = (
        select(Utilisateur)
        .outerjoin(Eleve, Eleve.utilisateur_id == Utilisateur.id)
        .where(Utilisateur.role != Role.invite)
    )
    if filtres.recherche and filtres.recherche.strip():
        # Les caractères spéciaux de LIKE sont échappés : « 100% » cherche bien « 100% ».
        texte = filtres.recherche.strip().lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        motif = f"%{texte}%"
        chiffres = "".join(c for c in texte if c.isdigit())
        requete = requete.where(
            or_(
                func.lower(Utilisateur.nom).like(motif, escape="\\"),
                func.lower(Utilisateur.prenom).like(motif, escape="\\"),
                func.lower(Utilisateur.identifiant).like(motif, escape="\\"),
                func.lower(Utilisateur.email).like(motif, escape="\\"),
                func.lower(Eleve.pseudonyme).like(motif, escape="\\"),
                # Le téléphone se cherche sans ses séparateurs, comme il est enregistré pour un encadreur. À partir de
                # 4 chiffres : « eleve1 » ne doit pas trouver tous les numéros qui contiennent un 1.
                Utilisateur.telephone.like(f"%{chiffres}%") if len(chiffres) >= 4 else false(),
            )
        )
    if filtres.profil:
        requete = requete.where(Utilisateur.role == filtres.profil)
    if filtres.statut:
        requete = requete.where(Utilisateur.statut == filtres.statut)
    if filtres.inscrit_depuis:
        requete = requete.where(Utilisateur.cree_le >= filtres.inscrit_depuis)
    if filtres.inscrit_avant:
        requete = requete.where(Utilisateur.cree_le < filtres.inscrit_avant)
    if filtres.dre:
        # Un élève ou un encadrant appartient à la DRE de son établissement ; visiteurs et collaborateurs n'en ont pas.
        dans_la_dre = (
            select(Etablissement.id).join(Iesg, Iesg.id == Etablissement.iesg_id).where(Iesg.dre_code == filtres.dre)
        )
        requete = requete.where(
            or_(
                Eleve.etablissement_id.in_(dans_la_dre),
                Utilisateur.id.in_(select(Encadreur.utilisateur_id).where(Encadreur.etablissement_id.in_(dans_la_dre))),
            )
        )
    if filtres.club_id:
        # Les membres actifs : élèves affiliés et encadrants rattachés, pas les demandes en attente.
        requete = requete.where(
            or_(
                Utilisateur.id.in_(
                    select(Adhesion.eleve_id).where(
                        Adhesion.club_id == filtres.club_id, Adhesion.etat == EtatAdhesion.active
                    )
                ),
                Utilisateur.id.in_(
                    select(Rattachement.encadreur_id).where(
                        Rattachement.club_id == filtres.club_id, Rattachement.etat == EtatRattachement.actif
                    )
                ),
            )
        )
    return requete


async def clubs_de_la_dre(db: AsyncSession, dre: str) -> list[ClubDuFiltre]:
    """Les clubs d'une DRE qui peuvent avoir des membres, pour le filtre de l'annuaire."""
    lignes = await db.execute(
        select(Club.id, Club.nom, Etablissement.nom)
        .join(Etablissement, Etablissement.id == Club.etablissement_id)
        .join(Iesg, Iesg.id == Etablissement.iesg_id)
        .where(Iesg.dre_code == dre, Club.etat.in_(CLUB_VIVANT))
        .order_by(Club.nom_normalise, Club.id)
    )
    return [ClubDuFiltre(id=i, nom=nom, etablissement=etablissement) for i, nom, etablissement in lignes]


async def compter(db: AsyncSession, filtres: FiltresInscrits) -> int:
    sous_requete = requete_filtree(filtres).with_only_columns(Utilisateur.id).subquery()
    return await db.scalar(select(func.count()).select_from(sous_requete)) or 0


async def lister(db: AsyncSession, filtres: FiltresInscrits, page: int, par_page: int) -> PageInscrits:
    requete = (
        requete_filtree(filtres)
        .order_by(Utilisateur.cree_le.desc(), Utilisateur.id)
        .offset((page - 1) * par_page)
        .limit(par_page)
    )
    inscrits = [Inscrit.model_validate(u) for u in (await db.scalars(requete)).all()]
    return PageInscrits(total=await compter(db, filtres), page=page, par_page=par_page, inscrits=inscrits)


async def historique(db: AsyncSession, utilisateur_id: UUID) -> list[EvenementJournal]:
    """Événements d'un compte, lus dans le journal : il fait foi."""
    requete = (
        select(JournalAudit)
        .where(
            or_(
                and_(JournalAudit.cible_type == "utilisateur", JournalAudit.cible_id == str(utilisateur_id)),
                # Les événements de ses contenus (spec 023) : le journal les cible par contenu.
                and_(
                    JournalAudit.cible_type == "contenu",
                    JournalAudit.cible_id.in_(
                        select(cast(Contenu.id, String)).where(Contenu.auteur_id == utilisateur_id)
                    ),
                ),
            )
        )
        .where(JournalAudit.action.in_(HISTORIQUE))
        .order_by(JournalAudit.quand.desc())
    )
    return [EvenementJournal.model_validate(e) for e in (await db.scalars(requete)).all()]


async def detail(db: AsyncSession, utilisateur_id: UUID) -> InscritDetail:
    utilisateur = await db.get(Utilisateur, utilisateur_id)
    if utilisateur is None:
        raise Introuvable
    donnees: dict[str, Any] = Inscrit.model_validate(utilisateur).model_dump()
    eleve = await db.get(Eleve, utilisateur.id)
    profil = (
        ProfilEleveAdmin(
            pseudonyme=eleve.pseudonyme,
            classe=eleve.classe,
            charte_version=eleve.charte_version,
            etablissement=await etablissement_rattache(db, eleve.etablissement_id),
            points=await points.resume(db, utilisateur.id, 50),
            club=await _club_de(db, utilisateur.id),
            ancien_eleve_le=utilisateur.ancien_eleve_le,
        )
        if eleve
        else None
    )
    suppression = await validations.en_cours(db, TypeDemande.suppression, utilisateur.id)
    return InscritDetail(
        **donnees,
        historique=await historique(db, utilisateur.id),
        eleve=profil,
        encadreur=await _profil_encadreur(db, utilisateur.id),
        carte=await carte_admin(db, utilisateur.id),
        version=await _version_du_profil(db, utilisateur.id, eleve),
        suppression_demandee_le=suppression.cree_le if suppression else None,
        suppression_demandee_par=suppression.demandeur_id if suppression else None,
    )


async def _version_du_profil(db: AsyncSession, utilisateur_id: UUID, eleve: Eleve | None) -> int | None:
    """Spec 045 : la version du profil, pour le verrou optimiste de la modification par l'équipe."""
    if eleve is not None:
        return eleve.version
    encadreur = await db.get(Encadreur, utilisateur_id)
    return encadreur.version if encadreur else None


async def _club_de(db: AsyncSession, utilisateur_id: UUID) -> ClubInscrit | None:
    """Le club dont cet élève est demandeur ou président, actif ou en attente d'abord (spec 019)."""
    club = await db.scalar(
        select(Club)
        .where(or_(Club.demandeur_id == utilisateur_id, Club.president_id == utilisateur_id))
        .order_by(
            case((Club.etat.in_(CLUB_VIVANT), 0), (Club.etat == EtatClub.en_attente, 1), else_=2),
            Club.demande_le.desc(),
        )
        .limit(1)
    )
    if club is None:
        return None
    return ClubInscrit(
        id=club.id,
        nom=club.nom,
        etat=club.etat,
        president=club.president_id == utilisateur_id and club.etat in CLUB_VIVANT,
        motif_refus=club.motif_refus,
    )


async def _profil_encadreur(db: AsyncSession, utilisateur_id: UUID) -> ProfilEncadreurAdmin | None:
    encadreur = await db.get(Encadreur, utilisateur_id)
    if encadreur is None:
        return None
    decideur = await db.get(Utilisateur, encadreur.decide_par) if encadreur.decide_par else None
    return ProfilEncadreurAdmin(
        fonction=encadreur.fonction,
        fonction_precision=encadreur.fonction_precision,
        discipline=encadreur.discipline,
        commune=encadreur.commune,
        charte_version=encadreur.charte_version,
        etablissement=await etablissement_rattache(db, encadreur.etablissement_id),
        etablissement_precedent=(
            await etablissement_rattache(db, encadreur.etablissement_precedent_id)
            if encadreur.etablissement_precedent_id
            else None
        ),
        etat=encadreur.etat,
        demande_le=encadreur.demande_le,
        decide_le=encadreur.decide_le,
        decide_par=f"{decideur.prenom} {decideur.nom}" if decideur else None,
        motif_refus=encadreur.motif_refus,
        points=await points.resume(db, utilisateur_id, 50),
    )


async def changer_statut(
    db: AsyncSession, auteur: Acces, utilisateur_id: UUID, nouveau: StatutCompte, motif: str, ip: str
) -> InscritDetail:
    """Élèves et encadrants seulement : les collaborateurs se gèrent depuis leur propre écran."""
    utilisateur = await db.scalar(select(Utilisateur).where(Utilisateur.id == utilisateur_id).with_for_update())
    if utilisateur is None:
        raise Introuvable
    if utilisateur.role is Role.admin:
        raise Refus("Un collaborateur se gère depuis l'écran des collaborateurs.")
    if utilisateur.statut is StatutCompte.efface:
        raise Refus(EFFACE)
    if utilisateur.statut is StatutCompte.effacement:
        # Spec 063 : le délai de suppression tient lieu de suspension ; l'équipe efface tout de suite au besoin.
        raise Refus("La suppression de ce compte est en cours : il ne compte déjà plus nulle part.")
    if utilisateur.statut is nouveau:
        raise Refus("Ce compte a déjà ce statut.")
    # Spec 079 : la personne garde sa place au classement ; sa sortie attend un super-administrateur.
    await places.retenir(db, utilisateurs=[utilisateur.id])
    avant = utilisateur.statut
    utilisateur.statut = nouveau
    if nouveau is not StatutCompte.actif:
        await couper_sessions(db, utilisateur.id)
    # Spec 033 : un compte suspendu ne compte plus dans les effectifs de son club ; réactivé, il compte à nouveau.
    await recalculer_clubs_du_membre(
        db, utilisateur.id, "compte_suspendu" if nouveau is not StatutCompte.actif else "compte_reactive",
        auteur.utilisateur.id,
    )  # fmt: skip
    await places.synchroniser(db, utilisateurs=[utilisateur.id])
    journaliser(
        db,
        "inscrit_suspendu" if nouveau is StatutCompte.suspendu else "inscrit_reactive",
        auteur.utilisateur,
        cible_type="utilisateur",
        cible_id=utilisateur.id,
        details={"avant": avant.value, "apres": nouveau.value, "motif": motif},
        adresse_ip=ip,
    )
    await db.commit()
    return await detail(db, utilisateur.id)
