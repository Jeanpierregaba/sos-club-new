"""La fiche d'un club (spec 070) : sa vie en public, et ses membres pour son seul cercle (ADR-0022).

En public : points, effectifs, encadrants (adultes, sous leur nom), événements publiés, forums publics en ligne.
Aucune donnée d'élève, pas même un pseudonyme. Pour les membres, les encadrants du club et l'équipe habilitée : le
prénom, le nom, la classe et le poste de chaque élève, et pour les deux premiers les forums privés du club.
"""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.catalogue import Action
from app.admin.dependances import acces_eventuel
from app.agenda.models import Evenement
from app.agenda.public import vue_publique
from app.agenda.schemas import EvenementPublic
from app.clubs import activation
from app.clubs.models import CLUB_VIVANT, Adhesion, Club, EtatAdhesion
from app.clubs.postes import du_club as bureau_du_club
from app.clubs.requetes import encadreurs_actifs
from app.clubs.schemas import EncadreurPublic, MembreFiche, VieDuClub
from app.comptes.inscription import Refus
from app.comptes.models import Utilisateur
from app.eleves.models import Eleve
from app.encadreurs.models import Encadreur
from app.forums.models import EtatForum, Forum, VisibiliteForum
from app.forums.schemas import ForumResume
from app.moderation.models import Contenu
from app.points import service as points

# Bornes de la fiche publique : elle reste légère, l'agenda et les forums ont leurs propres pages.
EVENEMENTS = 6
FORUMS = 10
INTROUVABLE = "Ce club est introuvable."


def membres_du_club(club_id: UUID):
    """Les membres du club : élèves qui comptent (affiliation confirmée, compte actif), hors anciens élèves (spec 034),
    qui ne sont plus membres. Le même ensemble pour le compteur public et la liste du cercle."""
    return activation.eleves_comptes(club_id).where(Utilisateur.ancien_eleve_le.is_(None))


async def nombre_de_membres(db: AsyncSession, club_id: UUID) -> int:
    return await db.scalar(select(func.count()).select_from(membres_du_club(club_id).subquery())) or 0


async def points_du_club(db: AsyncSession, club_id: UUID) -> float:
    """Le total des points du club depuis sa création : la somme de ses parts (ADR-0012)."""
    return (await points.scores_des_clubs(db, [club_id])).get(club_id, 0)


async def encadreurs_publics(db: AsyncSession, club_id: UUID) -> list[EncadreurPublic]:
    """Les encadrants qui comptent pour le club, par nom."""
    lignes = await db.execute(
        select(Utilisateur.prenom, Utilisateur.nom, Encadreur.fonction)
        .join(Encadreur, Encadreur.utilisateur_id == Utilisateur.id)
        .where(Utilisateur.id.in_(encadreurs_actifs(club_id)))
        .order_by(Utilisateur.nom, Utilisateur.prenom)
    )
    return [EncadreurPublic(prenom=prenom, nom=nom, fonction=fonction.value) for prenom, nom, fonction in lignes.all()]


async def evenements_du_club(db: AsyncSession, club_id: UUID) -> tuple[list[EvenementPublic], list[EvenementPublic]]:
    """Les événements publiés du club : les prochains, puis les plus récents des passés."""
    maintenant = datetime.now(UTC)
    publies = select(Evenement).where(Evenement.publie, Evenement.club_id == club_id)
    a_venir = await db.scalars(
        publies.where(Evenement.fin > maintenant).order_by(Evenement.debut, Evenement.id).limit(EVENEMENTS)
    )
    passes = await db.scalars(
        publies.where(Evenement.fin <= maintenant).order_by(Evenement.debut.desc(), Evenement.id).limit(EVENEMENTS)
    )
    return [await vue_publique(db, e) for e in a_venir.all()], [await vue_publique(db, e) for e in passes.all()]


async def _forums(db: AsyncSession, club_id: UUID, visibilite: VisibiliteForum) -> list[ForumResume]:
    """Les forums du club, ouverts d'abord, puis par activité. Un public n'apparaît qu'une fois en ligne."""
    from app.forums import vues

    requete = select(Forum).where(
        Forum.club_id == club_id, Forum.visibilite == visibilite, Forum.etat != EtatForum.retire
    )
    if visibilite is VisibiliteForum.public:
        requete = requete.join(Contenu, Contenu.id == Forum.contenu_id).where(Contenu.version_publiee_id.is_not(None))
    forums = await db.scalars(
        requete.order_by(
            (Forum.etat == EtatForum.ouvert).desc(), func.coalesce(Forum.dernier_message_le, Forum.cree_le).desc()
        ).limit(FORUMS)
    )
    return await vues.resumes(db, list(forums.all()))


async def forums_publics(db: AsyncSession, club_id: UUID) -> list[ForumResume]:
    return await _forums(db, club_id, VisibiliteForum.public)


async def _cercle(db: AsyncSession, utilisateur: Utilisateur, club: Club) -> str | None:
    """« club » pour un membre ou un encadrant du club, « equipe » pour un collaborateur habilité, sinon None."""
    from app.forums import acces

    if await acces.est_membre_du_club(db, utilisateur, club.id) or await acces.est_encadreur_du_club(
        db, utilisateur, club.id
    ):
        return "club"
    droits = await acces_eventuel(db, utilisateur)
    if droits is None or droits.double_auth_requise or not droits.a("clubs", Action.consulter):
        return None
    if droits.national or droits.collaborateur.perimetre_dre == await activation.dre_du_club(db, club.id):
        return "equipe"
    return None


async def vie_du_club(db: AsyncSession, utilisateur: Utilisateur, club_id: UUID) -> VieDuClub:
    """Les membres du club, par nom. Pour tout autre que son cercle, le club n'existe pas (404) : rien n'indique
    qu'il y aurait une liste à voir."""
    club = await db.scalar(select(Club).where(Club.id == club_id, Club.etat.in_(CLUB_VIVANT)))
    if club is None:
        raise Refus(INTROUVABLE, 404)
    cercle = await _cercle(db, utilisateur, club)
    if cercle is None:
        raise Refus(INTROUVABLE, 404)
    places = await bureau_du_club(db, club)
    lignes = await db.execute(
        select(Utilisateur.id, Utilisateur.prenom, Utilisateur.nom, Eleve.classe, Adhesion.id)
        .join(Eleve, Eleve.utilisateur_id == Utilisateur.id)
        .outerjoin(
            Adhesion,
            (Adhesion.eleve_id == Utilisateur.id)
            & (Adhesion.club_id == club.id)
            & (Adhesion.etat == EtatAdhesion.active),
        )
        .where(Utilisateur.id.in_(membres_du_club(club.id)))
        .order_by(func.lower(Utilisateur.nom), func.lower(Utilisateur.prenom), Utilisateur.id)
    )
    membres = [
        MembreFiche(
            prenom=prenom,
            nom=nom,
            classe=classe,
            president=utilisateur_id == club.president_id,
            poste=place.poste if (place := places.get(utilisateur_id)) and adhesion_id else None,
            rang=place.rang if place else None,
            intitule=place.intitule if place else None,
        )
        for utilisateur_id, prenom, nom, classe, adhesion_id in lignes.all()
    ]
    forums_prives = await _forums(db, club.id, VisibiliteForum.prive) if cercle == "club" else []
    return VieDuClub(membres=membres, forums_prives=forums_prives)
