"""Présentation des forums et des messages (spec 058) : signatures et compteurs, jamais le nom d'un élève."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.articles.public import ANCIEN_MEMBRE, FONCTIONS
from app.articles.schemas import Signature
from app.clubs.activation import en_service
from app.clubs.models import Adhesion, Club, EtatAdhesion
from app.comptes.models import Role, StatutCompte, Utilisateur
from app.eleves.models import Eleve
from app.encadreurs.models import Encadreur
from app.forums.models import EtatMessage, Forum, ForumMessage, VisibiliteForum
from app.forums.schemas import ForumResume
from app.moderation.models import Contenu, VersionContenu

MESSAGE_FORUM = "message_forum"
INCONNU = Signature(profil="inconnu", nom="Compte fermé")


async def signatures(db: AsyncSession, ids: set[UUID]) -> dict[UUID, Signature]:
    """Élève : son pseudonyme. Encadreur : prénom, initiale et fonction. Sans club : voir `avec_clubs`."""
    if not ids:
        return {}
    lignes = await db.execute(
        select(Utilisateur, Eleve.pseudonyme, Encadreur.fonction)
        .outerjoin(Eleve, Eleve.utilisateur_id == Utilisateur.id)
        .outerjoin(Encadreur, Encadreur.utilisateur_id == Utilisateur.id)
        .where(Utilisateur.id.in_(ids))
    )
    resultat = {}
    for compte, pseudonyme, fonction in lignes.all():
        # Spec 063 : effacé, le message reste, signé « Ancien membre ».
        if compte.statut is StatutCompte.efface:
            resultat[compte.id] = ANCIEN_MEMBRE
            continue
        # Suspendu, fermé ou en délai d'effacement : plus de pseudonyme ni de fonction.
        if compte.statut is not StatutCompte.actif:
            continue
        if compte.role is Role.eleve:
            resultat[compte.id] = Signature(profil="eleve", nom=pseudonyme or "Un élève")
        elif compte.role is Role.encadreur:
            initiale = f" {compte.nom.strip()[:1].upper()}." if compte.nom.strip() else ""
            resultat[compte.id] = Signature(
                profil="encadreur",
                nom=f"{compte.prenom.strip()}{initiale}",
                fonction=FONCTIONS[fonction] if fonction else None,
            )
    return resultat


async def clubs_des_eleves(db: AsyncSession, ids: set[UUID]) -> dict[UUID, str]:
    """Le club en service de chaque élève, pour ceux qui le montrent dans un forum public (Q20)."""
    if not ids:
        return {}
    lignes = await db.execute(
        select(Adhesion.eleve_id, Club.nom)
        .join(Club, Club.id == Adhesion.club_id)
        .where(Adhesion.eleve_id.in_(ids), Adhesion.etat == EtatAdhesion.active, en_service())
    )
    return {eleve_id: nom for eleve_id, nom in lignes.all()}


async def _compteurs(db: AsyncSession, forums: Sequence[Forum]) -> dict[UUID, tuple[int, int, datetime | None]]:
    """Messages lisibles, participants et dernier message de chaque forum."""
    prives = [f.id for f in forums if f.visibilite is VisibiliteForum.prive]
    publics = {f.contenu_id: f.id for f in forums if f.contenu_id is not None}
    resultat: dict[UUID, tuple[int, int, datetime | None]] = {}
    if prives:
        for i, n, p, d in await db.execute(
            select(
                ForumMessage.forum_id, func.count(), func.count(ForumMessage.auteur_id.distinct()),
                func.max(ForumMessage.cree_le),
            )
            .where(ForumMessage.forum_id.in_(prives), ForumMessage.etat == EtatMessage.visible)
            .group_by(ForumMessage.forum_id)
        ):  # fmt: skip
            resultat[i] = (n, p, d)
    if publics:
        for i, n, p, d in await db.execute(
            select(
                Contenu.parent_id, func.count(), func.count(Contenu.auteur_id.distinct()), func.max(Contenu.publie_le)
            )
            .where(
                Contenu.parent_id.in_(publics), Contenu.type == MESSAGE_FORUM, Contenu.version_publiee_id.is_not(None)
            )
            .group_by(Contenu.parent_id)
        ):
            resultat[publics[i]] = (n, p, d)
    return resultat


async def sujets(
    db: AsyncSession, forums: Sequence[Forum], *, publie: bool = True, pour: UUID | None = None
) -> dict[UUID, tuple[str, str, str]]:
    """Titre, axe et présentation de chaque forum. Un public : sa version en ligne ; à défaut, sa dernière version, pour
    l'équipe et les encadreurs (`publie=False`). La révision en cours ne se montre qu'à son auteur (`pour`)."""
    resultat = {f.id: (f.titre or "", f.axe_code or "", f.presentation or "") for f in forums if f.contenu_id is None}
    publics = {f.contenu_id: f.id for f in forums if f.contenu_id is not None}
    if publics:
        derniere = (
            select(VersionContenu.id)
            .where(VersionContenu.contenu_id == Contenu.id)
            .order_by(VersionContenu.numero.desc())
            .limit(1)
            .correlate(Contenu)
            .scalar_subquery()
        )
        publie = publie and pour is None
        version = (
            Contenu.version_publiee_id
            if publie
            else case(
                (
                    Contenu.auteur_id == pour,
                    func.coalesce(Contenu.version_travail_id, Contenu.version_publiee_id, derniere),
                ),
                else_=func.coalesce(Contenu.version_publiee_id, Contenu.version_travail_id, derniere),
            )
        )
        for contenu_id, donnees in await db.execute(
            select(Contenu.id, VersionContenu.donnees)
            .join(VersionContenu, VersionContenu.id == version)
            .where(Contenu.id.in_(publics))
        ):
            resultat[publics[contenu_id]] = (
                str(donnees.get("titre", "")), str(donnees.get("axe_code", "")), str(donnees.get("presentation", ""))
            )  # fmt: skip
    return resultat


async def resumes(
    db: AsyncSession, forums: Sequence[Forum], *, publie: bool = True, pour: UUID | None = None
) -> list[ForumResume]:
    textes = await sujets(db, forums, publie=publie, pour=pour)
    noms = {
        i: nom for i, nom in await db.execute(select(Club.id, Club.nom).where(Club.id.in_({f.club_id for f in forums})))
    }
    auteurs = await signatures(db, {f.cree_par for f in forums if f.cree_par})
    compteurs = await _compteurs(db, forums)
    resultat = []
    for f in forums:
        titre, axe, _ = textes.get(f.id, ("", "", ""))
        messages, participants, dernier = compteurs.get(f.id, (0, 0, None))
        resultat.append(
            ForumResume(
                id=f.id,
                visibilite=f.visibilite,
                etat=f.etat,
                titre=titre,
                axe_code=axe,
                club=noms.get(f.club_id, ""),
                anime_par=auteurs.get(f.cree_par) if f.cree_par else None,
                messages=messages,
                participants=participants,
                cree_le=f.cree_le,
                dernier_message_le=dernier,
            )
        )
    return resultat
