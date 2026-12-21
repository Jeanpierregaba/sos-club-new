"""La file de modération (spec 023, filtres de la spec 078) : ce que le collaborateur voit, dans quel ordre, et ce que
compte la pastille « À modérer ».

Les types publiés d'office (`types_d_office` : commentaires, partages) n'attendent personne. Ils ne se comptent nulle
part et se lisent à part, avec `automatiques`. Le périmètre du collaborateur est posé avant tout filtre.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from typing import Literal
from uuid import UUID

from sqlalchemy import Select, and_, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased
from sqlalchemy.sql.elements import ColumnElement

from app.admin.catalogue import Action
from app.admin.dependances import Acces
from app.clubs.models import Adhesion, Club, EtatAdhesion, EtatRattachement, Rattachement
from app.comptes.inscription import Refus
from app.comptes.models import Role, Utilisateur
from app.eleves.models import Eleve
from app.encadreurs.models import Encadreur
from app.moderation.models import Contenu, EtatContenu, EtatVersion, Photo, VersionContenu, VersionPhoto
from app.moderation.schemas import AuteurFile, ClubContenu, ElementFile, FileModeration, ParentContenu
from app.moderation.service import version_retiree_id
from app.moderation.types import TYPES, type_de, types_d_office
from app.recherche import contient
from app.referentiel.models import Etablissement

PAR_PAGE = 50
# Les textes d'un contenu où l'on cherche, tous types confondus : ni ses codes, ni ses liens, ni ses identifiants.
CHAMPS_CHERCHES = (
    "titre", "chapo", "texte", "presentation", "description", "objectif", "lieu", "contexte", "objectifs",
    "deroulement", "resultats", "difficultes", "recommandations", "synthese", "analyse", "perspectives",
)  # fmt: skip


@dataclass(frozen=True)
class Filtres:
    type: str | None = None
    axe: str | None = None
    dre: str | None = None
    iesg: UUID | None = None
    etablissement: UUID | None = None
    profil: Role | None = None
    club: str | None = None
    q: str | None = None
    # Première soumission, ou nouvelle version d'un contenu déjà en ligne.
    version: Literal["premiere", "nouvelle"] | None = None
    photos: Literal["avec", "sans"] | None = None
    du: date | None = None
    au: date | None = None


def peut_decider(acces: Acces, type_contenu: str, action: Action = Action.approuver) -> bool:
    type_ = type_de(type_contenu)
    if type_.retrait_par_approbation:
        action = Action.approuver
    return type_.domaine_droit is None or acces.a(type_.domaine_droit, action)


_Travail = aliased(VersionContenu)
_EtablissementAuteur = aliased(Etablissement)


# Un contenu dépublié n'a plus de version en ligne ni de travail : la file montre alors le brouillon de l'équipe
# s'il en a un (spec 074), sinon la version retirée du site, sinon (contenu ancien) sa dernière version ; jamais un
# brouillon abandonné.
_Derniere = aliased(VersionContenu)
_derniere = func.coalesce(
    select(_Derniere.id)
    .where(_Derniere.contenu_id == Contenu.id, _Derniere.par_equipe, _Derniere.etat == EtatVersion.travail)
    .order_by(_Derniere.numero.desc())
    .limit(1)
    .correlate(Contenu)
    .scalar_subquery(),
    version_retiree_id(),
    select(_Derniere.id)
    .where(_Derniere.contenu_id == Contenu.id, ~and_(_Derniere.par_equipe, _Derniere.etat == EtatVersion.retiree))
    .order_by(_Derniere.numero.desc())
    .limit(1)
    .correlate(Contenu)
    .scalar_subquery(),
)


# La version de l'auteur, dès qu'il l'a envoyée. Celle qu'il écrit encore est privée : ni montrée, ni cherchée.
_Envoyee = aliased(VersionContenu)
_envoyee = (
    select(_Envoyee.id)
    .where(_Envoyee.id == Contenu.version_travail_id, _Envoyee.etat != EtatVersion.travail)
    .correlate(Contenu)
    .scalar_subquery()
)


# Le club d'un contenu publié en son nom, sinon celui de son auteur (articles, commentaires, partages).
_ClubAuteur = aliased(Club)
_nom_club = func.coalesce(
    Club.nom,
    select(_ClubAuteur.nom)
    .join(Adhesion, Adhesion.club_id == _ClubAuteur.id)
    .where(Adhesion.eleve_id == Contenu.auteur_id, Adhesion.etat == EtatAdhesion.active)
    .limit(1)
    .correlate(Contenu)
    .scalar_subquery(),
    select(_ClubAuteur.nom)
    .join(Rattachement, Rattachement.club_id == _ClubAuteur.id)
    .where(Rattachement.encadreur_id == Contenu.auteur_id, Rattachement.etat == EtatRattachement.actif)
    .limit(1)
    .correlate(Contenu)
    .scalar_subquery(),
)


# Le contenu parent d'un commentaire (spec 025) : son adresse et son titre, celui de la version en ligne de
# préférence, sinon celui de la dernière version (un article dépublié depuis).
_Parent = aliased(Contenu)
_VersionParent = aliased(VersionContenu)
_titre_parent = (
    select(_VersionParent.donnees["titre"].astext)
    .where(_VersionParent.contenu_id == Contenu.parent_id)
    .order_by((_VersionParent.id == _Parent.version_publiee_id).desc(), _VersionParent.numero.desc())
    .limit(1)
    .correlate(Contenu, _Parent)
    .scalar_subquery()
)

Ligne = tuple[Contenu, Utilisateur, VersionContenu, str | None, str | None, str | None, str | None]


def requete_contenus(acces: Acces) -> Select[Ligne]:
    """Chaque contenu avec son auteur, la version qu'on modère (envoyée, sinon en ligne, sinon la dernière) et
    l'établissement de l'auteur, filtrés par le périmètre du collaborateur."""
    requete = (
        select(Contenu, Utilisateur, _Travail, _EtablissementAuteur.nom, _Parent.adresse, _titre_parent, Club.nom)
        .join(Utilisateur, Utilisateur.id == Contenu.auteur_id)
        .outerjoin(_Parent, _Parent.id == Contenu.parent_id)
        .outerjoin(Club, Club.id == Contenu.club_id)
        .join(_Travail, _Travail.id == func.coalesce(_envoyee, Contenu.version_publiee_id, _derniere))
        .outerjoin(Eleve, Eleve.utilisateur_id == Contenu.auteur_id)
        .outerjoin(Encadreur, Encadreur.utilisateur_id == Contenu.auteur_id)
        .outerjoin(
            _EtablissementAuteur,
            _EtablissementAuteur.id == func.coalesce(Eleve.etablissement_id, Encadreur.etablissement_id),
        )
    )
    if not acces.national:
        requete = requete.where(Contenu.dre_code == acces.collaborateur.perimetre_dre)
    return requete


def element(
    contenu: Contenu,
    auteur: Utilisateur,
    version: VersionContenu,
    etablissement: str | None,
    adresse_parent: str | None,
    titre_parent: str | None,
    nom_club: str | None,
    *,
    decision_possible: bool = True,
) -> ElementFile:
    return ElementFile(
        decision_possible=decision_possible,
        id=contenu.id,
        type=contenu.type,
        club=ClubContenu(id=contenu.club_id, nom=nom_club or "") if contenu.club_id is not None else None,
        depublication_possible=type_de(contenu.type).depublication,
        parent=ParentContenu(adresse=adresse_parent, titre=titre_parent or "")
        if contenu.parent_id is not None
        else None,
        correction_possible=type_de(contenu.type).correction,
        titre=type_de(contenu.type).titre(version.donnees),
        etat=contenu.etat,
        axe_code=version.donnees.get("axe_code"),
        auteur=AuteurFile(
            id=auteur.id,
            nom=f"{auteur.prenom} {auteur.nom}",
            identifiant=auteur.identifiant,
            profil=auteur.role.value,
            etablissement=etablissement,
            dre_code=contenu.dre_code,
        ),
        nouvelle_version=contenu.version_publiee_id is not None and version.id != contenu.version_publiee_id,
        en_ligne=contenu.version_publiee_id is not None,
        adresse=contenu.adresse,
        soumis_le=contenu.soumis_le,
        modifie_le=contenu.modifie_le,
        version=contenu.version,
    )


def _de_letat(etat: EtatContenu, automatiques: bool) -> ColumnElement[bool]:
    """Ce qu'un onglet montre. Les retirés et les refusés gardent tous les types : l'équipe y retrouve ses décisions."""
    if etat is EtatContenu.brouillon:
        # Un brouillon est un travail privé de l'auteur : il n'entre jamais dans la file.
        raise Refus("La file ne montre pas les brouillons.", 422)
    en_ligne = Contenu.version_publiee_id.is_not(None)
    if automatiques:
        # En ligne, ou encore en attente depuis avant la publication d'office de leur type.
        return and_(Contenu.type.in_(types_d_office()), or_(en_ligne, Contenu.etat == EtatContenu.en_attente))
    if etat is EtatContenu.publie:
        # « En ligne » : un article publié reste en ligne pendant qu'une nouvelle version se prépare.
        # Une proposition de fiche approuvée (spec 026) est appliquée, pas « en ligne » : elle n'a rien à retirer.
        appliques = [code for code, t in TYPES.items() if not t.depublication]
        return and_(en_ligne, Contenu.type.not_in([*appliques, *types_d_office()]))
    if etat is EtatContenu.en_attente:
        return and_(Contenu.etat == etat, Contenu.type.not_in(types_d_office()))
    return Contenu.etat == etat


def _conditions(f: Filtres) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = []
    if f.type:
        conditions.append(Contenu.type == f.type)
    if f.axe:
        conditions.append(_Travail.donnees["axe_code"].astext == f.axe)
    if f.dre:
        conditions.append(Contenu.dre_code == f.dre)
    if f.iesg:
        conditions.append(_EtablissementAuteur.iesg_id == f.iesg)
    if f.etablissement:
        conditions.append(_EtablissementAuteur.id == f.etablissement)
    if f.profil:
        conditions.append(Utilisateur.role == f.profil)
    if f.club and f.club.strip():
        conditions.append(contient(_nom_club, f.club.strip()))
    if f.version:
        nouvelle = and_(Contenu.version_publiee_id.is_not(None), _Travail.id != Contenu.version_publiee_id)
        conditions.append(nouvelle if f.version == "nouvelle" else ~nouvelle)
    if f.photos:
        illustre = exists().where(
            VersionPhoto.version_id == _Travail.id, Photo.id == VersionPhoto.photo_id, Photo.efface_le.is_(None)
        )
        conditions.append(illustre if f.photos == "avec" else ~illustre)
    # Les dates de soumission sont lues en UTC, l'heure de Lomé.
    if f.du:
        conditions.append(Contenu.soumis_le >= datetime.combine(f.du, time.min, UTC))
    if f.au:
        conditions.append(Contenu.soumis_le <= datetime.combine(f.au, time.max, UTC))
    if f.q and f.q.strip():
        texte = func.concat_ws(
            " ", *(_Travail.donnees[champ].astext for champ in CHAMPS_CHERCHES), Utilisateur.prenom, Utilisateur.nom,
            Utilisateur.identifiant, Eleve.pseudonyme, _nom_club, _EtablissementAuteur.nom, _titre_parent,
        )  # fmt: skip
        conditions.append(contient(texte, f.q.strip()))
    return conditions


async def file_attente(
    db: AsyncSession,
    acces: Acces,
    etat: EtatContenu,
    filtres: Filtres,
    *,
    automatiques: bool = False,
    ordre: Literal["recent", "ancien"] = "recent",
    page: int = 1,
) -> FileModeration:
    requete = requete_contenus(acces).where(_de_letat(etat, automatiques), *_conditions(filtres))
    total = await db.scalar(select(func.count()).select_from(requete.with_only_columns(Contenu.id).subquery()))
    # L'arrivée pour ce qui se lit au fil de l'eau ; la dernière décision pour les autres listes.
    quand = Contenu.soumis_le if automatiques or etat is EtatContenu.en_attente else Contenu.modifie_le
    tri = [quand.desc(), Contenu.id.desc()] if ordre == "recent" else [quand.asc(), Contenu.id.asc()]
    if automatiques:
        # Ce qui attend encore une décision passe devant, dans les deux sens.
        tri.insert(0, (Contenu.etat == EtatContenu.en_attente).desc())
    lignes = (await db.execute(requete.order_by(*tri).offset((page - 1) * PAR_PAGE).limit(PAR_PAGE))).all()
    return FileModeration(
        total=total or 0,
        page=page,
        par_page=PAR_PAGE,
        contenus=[element(*ligne, decision_possible=peut_decider(acces, ligne[0].type)) for ligne in lignes],
    )


def a_moderer() -> ColumnElement[bool]:
    """Les contenus qui attendent vraiment une décision : la pastille du menu et les compteurs du tableau de bord."""
    return _de_letat(EtatContenu.en_attente, automatiques=False)


async def compter_en_attente(db: AsyncSession, acces: Acces) -> int:
    requete = select(func.count()).select_from(Contenu).where(a_moderer())
    if not acces.national:
        requete = requete.where(Contenu.dre_code == acces.collaborateur.perimetre_dre)
    return (await db.scalar(requete)) or 0
