"""Retire de la production les données de test copiées depuis la préproduction (spec 070).

    cd /opt/sosclub/prod && docker compose exec -T api python -m app.retirer_donnees_de_test
    cd /opt/sosclub/prod && docker compose exec -T api python -m app.retirer_donnees_de_test --appliquer

Sont visés, et seulement eux, les comptes créés par `app.seed_preprod` : ses quatre identifiants exacts et ses
figurants (`figurant.preprod.encadreurN`, `figurant.preprod.eleveNN`). Sans `--appliquer`, la commande n'écrit
rien : elle montre ce qu'elle a trouvé. Avec `--appliquer`, en une transaction :

- les points de ces comptes sont annulés par des lignes négatives motivées (le registre ne se réécrit jamais) ;
- les élèves et les encadrants sont effacés comme par l'équipe (spec 063) ; le compte de l'équipe est révoqué ;
- le club de test reprend son nom par défaut ; vidé, il redevient « en constitution », sans ses points collectifs
  (lignes sans utilisateur) : les gains personnels d'un vrai membre parti du club restent les siens.

Les contenus publiés par ces comptes restent, signés « Ancien membre » : la commande les compte, l'équipe les retire
depuis la modération si elle le souhaite. Relancée, la commande ne trouve plus rien.
"""

import argparse
import asyncio
import re
import sys
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy import ColumnElement, Select, delete, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.admin.collaborateurs import annuler_demande, verrouiller_super_admins
from app.admin.double_auth import reinitialiser
from app.admin.journal import journaliser
from app.admin.models import Collaborateur
from app.agenda.models import Evenement
from app.clubs import activation
from app.clubs.models import (
    ADHESION_EN_COURS,
    CLUB_EN_SERVICE,
    RATTACHEMENT_EN_COURS,
    Adhesion,
    Club,
    ClubAxe,
    EtatClub,
    Rattachement,
)
from app.comptes import effacement
from app.comptes.inscription import Refus
from app.comptes.models import Role, StatutCompte, Utilisateur
from app.comptes.service import annuler_liens, couper_sessions
from app.config import settings
from app.forums.models import EtatForum, Forum
from app.moderation.models import Contenu, EtatContenu
from app.points import service as points
from app.points.models import MouvementPoints, Semestre
from app.referentiel.models import Etablissement
from app.referentiel.normalisation import normaliser
from app.seed_preprod import COMPTES, NOM_CLUB

MOTIF = "Données de test retirées de la production (spec 070)."
CAUSE = "donnees_de_test_retirees"
# La description que le seed donne au club de test.
DESCRIPTION_DU_SEED = "Club de test de la préproduction."
IDENTIFIANTS = frozenset(compte[0] for compte in COMPTES)
FIGURANT = re.compile(r"figurant\.preprod\.(encadreur[0-9]+|eleve[0-9]{2,})")


class Impossible(Exception):
    """Le retrait laisserait la production dans un état interdit : rien n'est écrit."""


@dataclass(frozen=True)
class CompteVise:
    id: UUID
    identifiant: str
    role: Role
    nom: str
    statut: StatutCompte


@dataclass(frozen=True)
class ClubTouche:
    id: UUID
    nom: str
    etat: EtatClub
    score: float


@dataclass
class Bilan:
    comptes: list[CompteVise] = field(default_factory=list)
    clubs: list[ClubTouche] = field(default_factory=list)
    # Gains de ces comptes pas encore annulés, et points collectifs des clubs qui se videront.
    lignes_de_points: int = 0
    points: int = 0
    lignes_collectives: int = 0
    contenus_publies: int = 0
    forums_ouverts: int = 0
    evenements: int = 0
    clubs_vides: list[UUID] = field(default_factory=list)
    # Semestres créés par `preparer_semestre` du seed : les classements du semestre en dépendent.
    semestres_de_demonstration: list[str] = field(default_factory=list)
    # Après `--appliquer` : lignes d'annulation écrites.
    annulations: int = 0


def autorise(environnement: str, *, forcer: bool) -> bool:
    """En production seulement : ailleurs, ces comptes sont voulus (préproduction) ou absents (local)."""
    return environnement == "prod" or forcer


def _gains_ouverts(condition: ColumnElement[bool]) -> Select[tuple[MouvementPoints]]:
    """Les lignes du registre qui ne sont ni une annulation, ni déjà annulées."""
    annulation = aliased(MouvementPoints)
    return (
        select(MouvementPoints)
        .where(condition, MouvementPoints.annule_id.is_(None))
        .where(~exists().where(annulation.annule_id == MouvementPoints.id))
        .order_by(MouvementPoints.cree_le, MouvementPoints.id)
    )


async def _comptes(db: AsyncSession) -> list[Utilisateur]:
    candidats = await db.scalars(
        select(Utilisateur)
        .where(or_(Utilisateur.identifiant.in_(IDENTIFIANTS), Utilisateur.identifiant.like("figurant.preprod.%")))
        # Déjà effacé ou révoqué : il n'y a plus rien à retirer.
        .where(Utilisateur.statut.not_in((StatutCompte.efface, StatutCompte.revoque)))
        .order_by(Utilisateur.identifiant)
    )
    return [u for u in candidats.all() if u.identifiant in IDENTIFIANTS or FIGURANT.fullmatch(u.identifiant)]


async def _clubs(db: AsyncSession, ids: list[UUID]) -> list[Club]:
    """Les clubs où ces comptes sont membres, encadrants ou présidents, et le club de test sous son nom."""
    club_ids = select(Adhesion.club_id).where(Adhesion.eleve_id.in_(ids), Adhesion.etat.in_(ADHESION_EN_COURS))
    club_ids = club_ids.union(
        select(Rattachement.club_id).where(
            Rattachement.encadreur_id.in_(ids), Rattachement.etat.in_(RATTACHEMENT_EN_COURS)
        ),
        select(Club.id).where(Club.president_id.in_(ids)),
        select(Club.id).where(Club.nom == NOM_CLUB),
    )
    return list((await db.scalars(select(Club).where(Club.id.in_(club_ids)).order_by(Club.nom))).all())


def _collectives(club_id: UUID) -> ColumnElement[bool]:
    """Les points collectifs du club : ses lignes sans utilisateur. Jamais les gains personnels d'un membre."""
    return (MouvementPoints.club_id == club_id) & MouvementPoints.utilisateur_id.is_(None)


async def _trouver(db: AsyncSession) -> tuple[list[Utilisateur], list[Club], Bilan]:
    comptes = await _comptes(db)
    ids = [u.id for u in comptes]
    clubs = await _clubs(db, ids)
    scores = await points.scores_des_clubs(db, [c.id for c in clubs])
    gains = (await db.scalars(_gains_ouverts(MouvementPoints.utilisateur_id.in_(ids)))).all()
    vides = [c.id for c in clubs if await _est_vide(db, c.id, sauf=ids)]
    collectives = 0
    for club_id in vides:
        collectives += len((await db.scalars(_gains_ouverts(_collectives(club_id)))).all())
    semestres = await db.scalars(
        select(Semestre.libelle).where(Semestre.libelle.like("Semestre de démonstration %")).order_by(Semestre.debut)
    )
    bilan = Bilan(
        comptes=[CompteVise(u.id, u.identifiant, u.role, f"{u.prenom} {u.nom}", u.statut) for u in comptes],
        clubs=[ClubTouche(c.id, c.nom, c.etat, scores.get(c.id, 0)) for c in clubs],
        lignes_de_points=len(gains),
        points=sum(g.montant for g in gains),
        lignes_collectives=collectives,
        contenus_publies=await db.scalar(
            select(func.count()).where(Contenu.auteur_id.in_(ids), Contenu.etat == EtatContenu.publie)
        )
        or 0,
        forums_ouverts=await db.scalar(
            select(func.count()).where(Forum.cree_par.in_(ids), Forum.etat == EtatForum.ouvert)
        )
        or 0,
        evenements=await db.scalar(select(func.count()).where(Evenement.cree_par.in_(ids))) or 0,
        clubs_vides=vides,
        semestres_de_demonstration=list(semestres.all()),
    )
    return comptes, clubs, bilan


async def trouver(db: AsyncSession) -> Bilan:
    """Ce que le retrait toucherait. N'écrit rien."""
    return (await _trouver(db))[2]


async def _verifier_super_admin(db: AsyncSession, ids: list[UUID]) -> None:
    """Il doit rester au moins un super-administrateur actif qui n'est pas un compte de test."""
    await verrouiller_super_admins(db)
    if not await db.scalar(select(Collaborateur.utilisateur_id).where(Collaborateur.utilisateur_id.in_(ids)).limit(1)):
        return
    autres = await db.scalar(
        select(func.count())
        .select_from(Collaborateur)
        .join(Utilisateur, Utilisateur.id == Collaborateur.utilisateur_id)
        .where(
            Collaborateur.super_admin.is_(True),
            Collaborateur.fin_acces.is_(None),
            Utilisateur.statut == StatutCompte.actif,
            Utilisateur.id.not_in(ids),
        )
    )
    if not autres:
        raise Impossible(
            "Aucun autre super-administrateur actif : crée d'abord un vrai compte de super-administrateur, puis relance."
        )


async def _revoquer(db: AsyncSession, compte: Utilisateur) -> None:
    """Le compte de l'équipe de test : révoqué, sans double authentification ni session, comme depuis l'admin."""
    collaborateur = await db.scalar(
        select(Collaborateur).where(Collaborateur.utilisateur_id == compte.id).with_for_update()
    )
    avant = compte.statut
    compte.statut = StatutCompte.revoque
    await db.flush()
    await couper_sessions(db, compte.id)
    await annuler_liens(db, compte.id)
    await reinitialiser(db, compte.id)
    if collaborateur is not None:
        await annuler_demande(db, collaborateur.id)
        # Un compte révoqué ne suit plus son rôle : ses droits restent ceux du jour.
        collaborateur.sur_mesure = True
        collaborateur.version += 1
    journaliser(
        db, "collaborateur_revoque", None, cible_type="collaborateur",
        cible_id=collaborateur.id if collaborateur else compte.id,
        details={"avant": avant.value, "apres": StatutCompte.revoque.value, "motif": MOTIF},
    )  # fmt: skip


async def _est_vide(db: AsyncSession, club_id: UUID, sauf: list[UUID] | None = None) -> bool:
    """Plus aucun élève ni encadrant en cours (hors `sauf`, les comptes de test) : il ne reste que l'établissement."""
    sauf = sauf or []
    adhesion = await db.scalar(
        select(Adhesion.id)
        .where(Adhesion.club_id == club_id, Adhesion.etat.in_(ADHESION_EN_COURS), Adhesion.eleve_id.not_in(sauf))
        .limit(1)
    )
    rattachement = await db.scalar(
        select(Rattachement.id)
        .where(
            Rattachement.club_id == club_id,
            Rattachement.etat.in_(RATTACHEMENT_EN_COURS),
            Rattachement.encadreur_id.not_in(sauf),
        )
        .limit(1)
    )
    return adhesion is None and rattachement is None


async def _remettre_le_club(db: AsyncSession, club: Club) -> int | None:
    """Le nom et la description du seed disparaissent ; vidé, le club redevient « en constitution », sans ses points
    collectifs (ses lignes sans utilisateur). Renvoie le nombre de lignes annulées, ou None s'il n'est pas vide."""
    if club.nom == NOM_CLUB:
        etablissement = await db.scalar(select(Etablissement.nom).where(Etablissement.id == club.etablissement_id))
        nom = f"Club Santé — {etablissement}"[:150]
        club.nom, club.nom_normalise = nom, normaliser(nom)
    if club.description == DESCRIPTION_DU_SEED:
        club.description = None
    if not await _est_vide(db, club.id):
        return None
    annulations = 0
    for gain in (await db.scalars(_gains_ouverts(_collectives(club.id)))).all():
        if await points.annuler(db, gain, motif=MOTIF) is not None:
            annulations += 1
    # Les axes du club vide étaient ceux du seed : un vrai club choisira les siens.
    await db.execute(delete(ClubAxe).where(ClubAxe.club_id == club.id))
    if club.etat in (*CLUB_EN_SERVICE, EtatClub.suspendu):
        await activation.remettre_en_constitution(db, club, CAUSE)
    return annulations


async def retirer(db: AsyncSession) -> Bilan:
    """Retire les données de test. Ne valide pas la transaction : l'appelant le fait, ou annule tout."""
    comptes, clubs, bilan = await _trouver(db)
    ids = [u.id for u in comptes]
    if not ids and not clubs:
        return bilan
    await _verifier_super_admin(db, ids)

    # La présidence d'abord : l'effacement refuse un président (spec 063).
    for club in clubs:
        if club.president_id in ids:
            journaliser(
                db, "club_president_retire", None, cible_type="club", cible_id=club.id,
                details={"president_id": str(club.president_id), "motif": MOTIF},
            )  # fmt: skip
            club.president_id = None
    await db.flush()

    annulations = 0
    for gain in (await db.scalars(_gains_ouverts(MouvementPoints.utilisateur_id.in_(ids)))).all():
        if await points.annuler(db, gain, motif=MOTIF) is not None:
            annulations += 1

    for compte in comptes:
        if compte.role in effacement.ROLES:
            await effacement.effacer(db, compte.id, par="equipe", auteur=None, motif=MOTIF)
        else:
            await _revoquer(db, compte)

    bilan.clubs_vides = []
    for club in clubs:
        await db.refresh(club)
        annulees = await _remettre_le_club(db, club)
        if annulees is not None:
            annulations += annulees
            bilan.clubs_vides.append(club.id)
    journaliser(
        db, "donnees_de_test_retirees", None,
        details={"comptes": [u.identifiant for u in bilan.comptes], "clubs": [str(c.id) for c in clubs]},
    )  # fmt: skip
    await db.flush()
    bilan.annulations = annulations
    return bilan


def _afficher(bilan: Bilan, applique: bool) -> None:
    if not bilan.comptes and not bilan.clubs:
        print("Aucune donnée de test trouvée : rien à retirer.")
        return
    print(f"Comptes de test ({len(bilan.comptes)}) :")
    for compte in bilan.comptes:
        print(f"  {compte.identifiant:32} {compte.role.value:10} {compte.statut.value:10} {compte.nom}")
    print(f"Clubs touchés ({len(bilan.clubs)}) :")
    for club in bilan.clubs:
        print(f"  {club.nom} — {club.etat.value}, {club.score:g} points ({club.id})")
    print(f"Gains de points de ces comptes : {bilan.lignes_de_points} lignes, {bilan.points} points.")
    print(
        f"Clubs qui se vident : {len(bilan.clubs_vides)}, avec {bilan.lignes_collectives} lignes de points collectifs."
    )
    print(
        f"Restent en ligne, signés « Ancien membre » : {bilan.contenus_publies} contenus publiés, "
        f"{bilan.forums_ouverts} forums ouverts, {bilan.evenements} événements."
    )
    if bilan.semestres_de_demonstration:
        print(
            "À vérifier dans l'admin, la commande n'y touche pas : semestre(s) créé(s) par le seed, "
            f"{', '.join(bilan.semestres_de_demonstration)}."
        )
    if applique:
        print(
            f"Fait. {bilan.annulations} lignes de points annulées ; "
            f"{len(bilan.clubs_vides)} club(s) vidé(s), remis « en constitution »."
        )
    else:
        print("Étape à blanc : rien n'a été écrit. Relance avec --appliquer pour retirer ces données.")


async def _principal(appliquer: bool) -> Bilan:
    from app.db import SessionLocal, engine

    try:
        async with SessionLocal() as db:
            if not appliquer:
                return await trouver(db)
            bilan = await retirer(db)
            await db.commit()
            return bilan
    finally:
        await engine.dispose()


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Retire de la production les données de test de la préproduction.")
    parser.add_argument("--appliquer", action="store_true", help="Retirer vraiment (sinon : étape à blanc).")
    parser.add_argument("--forcer", action="store_true", help="Tourner hors production (tests seulement).")
    options = parser.parse_args(arguments)
    if not autorise(settings.environnement, forcer=options.forcer):
        print(
            f"Refusé : cette commande ne tourne qu'en production (ENVIRONNEMENT={settings.environnement}).",
            file=sys.stderr,
        )
        return 1
    try:
        bilan = asyncio.run(_principal(options.appliquer))
    except (Impossible, Refus) as erreur:
        print(f"Refusé : {erreur}", file=sys.stderr)
        return 1
    _afficher(bilan, options.appliquer)
    return 0


if __name__ == "__main__":
    sys.exit(main())
