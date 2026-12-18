"""Lecture du journal d'audit (spec 076) : la liste filtrée et la fiche d'une entrée, avec leur contexte.

Rien ici n'écrit dans le journal : il reste en ajout seul (ADR-0008).
"""

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Row, Text, cast, func, literal, select, text
from sqlalchemy.dialects.postgresql import JSONPATH, distinct_on
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.admin import journal_contexte
from app.admin.models import Collaborateur, RoleCollaborateur
from app.admin.schemas import (
    DreJournal,
    EntreeJournal,
    OperationJournal,
    PageJournal,
    PersonneJournal,
    ReferenceJournal,
)
from app.bibliotheque.models import Ressource
from app.clubs.models import Club
from app.comptes.models import Role, StatutCompte, Utilisateur
from app.forums.models import Forum
from app.moderation.models import VersionContenu
from app.quiz.models import Quiz
from app.referentiel.models import Etablissement, Iesg

# « aucun » : les opérations sans auteur (tâches automatiques, demandes d'effacement).
SANS_AUTEUR = "aucun"
_UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
# Au-delà, les identifiants des détails restent tels quels : une entrée en compte rarement plus d'une dizaine.
MAX_REFERENCES = 50


@dataclass(frozen=True)
class Filtres:
    auteur: UUID | None = None
    actions: tuple[str, ...] = ()
    depuis: datetime | None = None
    avant: datetime | None = None
    q: str | None = None
    profil_auteur: Role | str | None = None
    profil_concerne: Role | None = None
    dre: str | None = None
    iesg: UUID | None = None
    etablissement: UUID | None = None
    club: UUID | None = None
    concerne: UUID | None = None
    cible_type: str | None = None
    cible_id: str | None = None


def _motif(texte: str) -> str:
    """Le texte cherché, au milieu de n'importe quoi : ses `%` et `_` se cherchent tels quels."""
    echappe = texte.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{echappe}%"


def _sans_accents(colonne: ColumnElement) -> ColumnElement:
    return func.lower(func.unaccent(colonne))


def _conditions_de_base(c: Any, f: Filtres) -> list[ColumnElement]:
    """Les filtres sur les colonnes du journal lui-même."""
    conditions: list[ColumnElement] = []
    if f.auteur:
        conditions.append(c.auteur_id == f.auteur)
    if f.actions:
        conditions.append(c.action.in_(f.actions))
    if f.depuis:
        conditions.append(c.quand >= f.depuis)
    if f.avant:
        conditions.append(c.quand < f.avant)
    if f.cible_type:
        conditions.append(c.cible_type == f.cible_type)
    if f.cible_id:
        conditions.append(c.cible_id == f.cible_id)
    if f.profil_auteur == SANS_AUTEUR:
        conditions.append(c.auteur_id.is_(None))
    return conditions


def _conditions_de_contexte(c: Any, f: Filtres) -> list[ColumnElement]:
    """Les filtres sur le contexte : ils obligent à le calculer pour chaque entrée."""
    conditions: list[ColumnElement] = []
    if f.profil_auteur and f.profil_auteur != SANS_AUTEUR:
        conditions.append(c.auteur_profil == f.profil_auteur)
    if f.profil_concerne:
        conditions.append(c.concerne_profil == f.profil_concerne)
    if f.dre:
        conditions.append(c.dre_code == f.dre)
    if f.iesg:
        conditions.append(c.iesg_id == f.iesg)
    if f.etablissement:
        conditions.append(c.etablissement_id == f.etablissement)
    if f.club:
        conditions.append(c.club_id == f.club)
    if f.concerne:
        conditions.append(c.concerne_id == f.concerne)
    if f.q:
        texte = func.concat_ws(
            " ", c.auteur_libelle, c.auteur_pseudonyme, c.concerne_prenom, c.concerne_nom, c.concerne_identifiant,
            c.concerne_pseudonyme, c.club_nom, c.etablissement_nom, c.iesg_nom, c.cible_libelle, _valeurs(c.details),
        )  # fmt: skip
        conditions.append(_sans_accents(texte).like(_sans_accents(literal(_motif(f.q), Text)), escape="\\"))
    return conditions


# Les valeurs des détails, sans leurs clés : chercher « motif » ne ramène pas toutes les entrées qui en ont un.
def _valeurs(details: ColumnElement) -> ColumnElement:
    chemin = cast(literal('strict $.** ? (@.type() != "object" && @.type() != "array")'), JSONPATH)
    return cast(func.jsonb_path_query_array(details, chemin), Text)


def _personne(ligne: Row) -> PersonneJournal | None:
    if ligne.concerne_id is None:
        return None
    efface = ligne.concerne_statut == StatutCompte.efface
    existe = ligne.concerne_prenom is not None and not efface
    return PersonneJournal(
        id=ligne.concerne_id,
        profil=ligne.concerne_profil,
        libelle=f"{ligne.concerne_prenom} {ligne.concerne_nom}" if existe else None,
        identifiant=ligne.concerne_identifiant if existe else None,
        pseudonyme=ligne.concerne_pseudonyme if existe else None,
        efface=efface,
    )


def _champs(ligne: Row) -> dict[str, Any]:
    entree = ligne.JournalAudit
    return {
        "id": entree.id,
        "quand": entree.quand,
        "auteur_id": entree.auteur_id,
        "auteur_libelle": entree.auteur_libelle,
        "auteur_profil": ligne.auteur_profil,
        "action": entree.action,
        "cible_type": entree.cible_type,
        "cible_id": entree.cible_id,
        "cible_libelle": ligne.cible_libelle,
        "perimetre": entree.perimetre,
        "details": entree.details,
        "concerne": _personne(ligne),
        "club": ReferenceJournal(id=ligne.club_id, nom=ligne.club_nom) if ligne.club_id else None,
        "etablissement": (
            ReferenceJournal(id=ligne.etablissement_id, nom=ligne.etablissement_nom) if ligne.etablissement_id else None
        ),
        "iesg": ReferenceJournal(id=ligne.iesg_id, nom=ligne.iesg_nom) if ligne.iesg_id else None,
        "dre": DreJournal(code=ligne.dre_code, nom=ligne.dre_nom) if ligne.dre_code else None,
    }


async def _sans_jit(db: AsyncSession) -> None:
    """Les jointures sur des expressions trompent les estimations de PostgreSQL : il compilerait la requête à la volée
    (JIT) pour des secondes, quand elle s'exécute en quelques dizaines de millisecondes. Vaut pour la transaction."""
    await db.execute(text("SET LOCAL jit = off"))


async def lister(db: AsyncSession, filtres: Filtres, page: int, par_page: int) -> PageJournal:
    await _sans_jit(db)
    J = journal_contexte.J
    requete = journal_contexte.requete()
    contexte = requete.subquery("contexte")
    par_contexte = _conditions_de_contexte(contexte.c, filtres)
    if par_contexte:
        # Le contexte se calcule pour toutes les entrées en un passage, puis se trie : sans cette étape, PostgreSQL
        # parcourt le journal par date et recalcule le contexte entrée par entrée.
        trouvees = (
            select(contexte.c.id, contexte.c.quand)
            .where(*_conditions_de_base(contexte.c, filtres), *par_contexte)
            .cte("trouvees")
            .prefix_with("MATERIALIZED")
        )
        source: Any = trouvees
    else:
        # Sans filtre de contexte, le journal seul suffit à compter et à choisir la page.
        source = select(J.id, J.quand).where(*_conditions_de_base(J, filtres)).subquery("trouvees")
    total = await db.scalar(select(func.count()).select_from(source)) or 0
    ids = (
        await db.scalars(
            select(source.c.id)
            .order_by(source.c.quand.desc(), source.c.id.desc())
            .offset((page - 1) * par_page)
            .limit(par_page)
        )
    ).all()
    # Le contexte complet, pour les seules lignes de la page.
    lignes = (await db.execute(requete.where(J.id.in_(ids)).order_by(J.quand.desc(), J.id.desc()))).all() if ids else []
    return PageJournal(
        total=total, page=page, par_page=par_page, evenements=[OperationJournal(**_champs(ligne)) for ligne in lignes]
    )


def _uuids(valeur: Any, trouves: set[UUID]) -> None:
    """Les identifiants UUID d'un détail, à toute profondeur."""
    if isinstance(valeur, str) and _UUID.match(valeur):
        trouves.add(UUID(valeur))
    elif isinstance(valeur, dict):
        for v in valeur.values():
            _uuids(v, trouves)
    elif isinstance(valeur, list):
        for v in valeur:
            _uuids(v, trouves)


async def _references(db: AsyncSession, details: dict[str, Any]) -> dict[str, str]:
    """Le libellé de chaque identifiant connu des détails : compte, club, établissement, IESG, forum, document, quiz,
    rôle ou contenu. Un identifiant inconnu n'y figure pas."""
    ids: set[UUID] = set()
    _uuids(details, ids)
    if not ids:
        return {}
    ids = set(sorted(ids)[:MAX_REFERENCES])
    trouves: dict[UUID, str] = {}
    for u in await db.execute(select(Utilisateur.id, Utilisateur.prenom, Utilisateur.nom, Utilisateur.statut).where(
        Utilisateur.id.in_(ids)
    )):  # fmt: skip
        trouves[u.id] = "Compte effacé" if u.statut is StatutCompte.efface else f"{u.prenom} {u.nom}"
    for c in await db.execute(
        select(Collaborateur.id, Collaborateur.prenom, Collaborateur.nom).where(Collaborateur.id.in_(ids))
    ):
        trouves[c.id] = f"{c.prenom} {c.nom}"
    for modele, colonne in (
        (Club, Club.nom), (Etablissement, Etablissement.nom), (Iesg, Iesg.nom), (Forum, Forum.titre),
        (Ressource, Ressource.titre), (Quiz, Quiz.titre), (RoleCollaborateur, RoleCollaborateur.nom),
    ):  # fmt: skip
        for ligne in await db.execute(select(modele.id, colonne).where(modele.id.in_(ids), colonne.is_not(None))):
            trouves[ligne[0]] = ligne[1]
    dernieres = (
        select(VersionContenu.contenu_id, VersionContenu.donnees["titre"].astext.label("titre"))
        .ext(distinct_on(VersionContenu.contenu_id))
        .where(VersionContenu.contenu_id.in_(ids))
        .order_by(VersionContenu.contenu_id, VersionContenu.numero.desc())
    )
    for v in await db.execute(dernieres):
        if v.titre:
            trouves[v.contenu_id] = v.titre
    return {str(cle): libelle for cle, libelle in trouves.items()}


async def entree(db: AsyncSession, entree_id: UUID, *, super_admin: bool) -> EntreeJournal | None:
    await _sans_jit(db)
    requete = journal_contexte.requete()
    ligne = (await db.execute(requete.where(journal_contexte.J.id == entree_id))).one_or_none()
    if ligne is None:
        return None
    return EntreeJournal(
        **_champs(ligne),
        references=await _references(db, ligne.JournalAudit.details),
        adresse_ip=ligne.JournalAudit.adresse_ip if super_admin else None,
    )
