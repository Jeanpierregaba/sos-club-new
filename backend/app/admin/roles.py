"""Les rôles des collaborateurs (spec 059). Les droits effectifs restent dans `permission` : enregistrer un rôle réécrit,
dans la même transaction, ceux des collaborateurs qui le suivent.

Ordre des verrous, partout : le rôle, puis les super-administrateurs, puis les collaborateurs par identifiant, puis le
compte."""

from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.admin.auteur import toujours_super_admin
from app.admin.catalogue import DROITS_DES_ROLES, LIBELLES_ROLES, SENSIBLES, Action, droit_existe
from app.admin.dependances import Acces
from app.admin.double_auth import double_auth_active
from app.admin.erreurs import Introuvable, Refus
from app.admin.journal import journaliser
from app.admin.models import Collaborateur, Permission, PermissionRole, RoleCollaborateur
from app.admin.schemas import (
    ApercuRole,
    Droit,
    PersonneTouchee,
    RoleApercuEntree,
    RoleDetail,
    RoleEntree,
    RoleModifEntree,
    RoleResume,
)
from app.comptes.service import VIOLATION_UNICITE
from app.referentiel.normalisation import normaliser

DELAI_PROTECTION = timedelta(hours=24)


def fin_du_delai(debut: datetime | None) -> datetime | None:
    """La fin des 24 heures de protection, si elle n'est pas passée."""
    fin = debut and debut + DELAI_PROTECTION
    return fin if fin and fin > datetime.now(UTC) else None


type Droits = set[tuple[str, Action]]

MESSAGE_CHANGE = "Cette page a changé entre-temps. Recharge-la."
RESERVES = {"super-administrateur", "super administrateur", "sur mesure"}


def charger_roles(connexion: Connection) -> None:
    """Les rôles d'origine, sans toucher aux lignes présentes. Sert aux tests ; la migration a sa propre copie figée."""
    for role, droits in DROITS_DES_ROLES.items():
        nom = LIBELLES_ROLES[role]
        identifiant = connexion.execute(
            insert(RoleCollaborateur)
            .values(code=role.value, nom=nom, nom_normalise=normaliser(nom))
            .on_conflict_do_nothing()
            .returning(RoleCollaborateur.id)
        ).scalar()
        if identifiant:
            connexion.execute(
                insert(PermissionRole).values([{"role_id": identifiant, "module": m, "action": a} for m, a in droits])
            )


def droits_valides(droits: Iterable[Droit]) -> Droits:
    resultat = set()
    for droit in droits:
        if not droit_existe(droit.module, droit.action):
            raise Refus(f"Droit inconnu : {droit.module} / {droit.action.value}.", 422)
        resultat.add((droit.module, droit.action))
    return resultat


def en_liste(droits: Droits) -> list[Droit]:
    return [Droit(module=m, action=a) for m, a in sorted(droits)]


def textes(droits: Droits) -> list[str]:
    return sorted(f"{m}:{a.value}" for m, a in droits)


def refuser_sensibles_ajoutes(collaborateur: Collaborateur, ajoutes: Droits) -> None:
    """Après un changement d'adresse, aucun droit sensible de plus pendant 24 heures : on ne peut pas les retirer, prendre
    le compte sans double authentification, puis les rendre."""
    if ajoutes & SENSIBLES and fin_du_delai(collaborateur.email_change_le):
        raise Refus(
            f"L'adresse de {collaborateur.prenom} {collaborateur.nom} vient de changer : aucun droit sensible ne peut "
            "lui être ajouté pendant 24 heures."
        )


async def droits_du_role(db: AsyncSession, role_id: UUID) -> Droits:
    lignes = await db.execute(
        select(PermissionRole.module, PermissionRole.action).where(PermissionRole.role_id == role_id)
    )
    return {(module, Action(action)) for module, action in lignes}


async def verrouiller(db: AsyncSession, role_id: UUID) -> RoleCollaborateur:
    role = await db.scalar(
        select(RoleCollaborateur)
        .where(RoleCollaborateur.id == role_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if role is None:
        raise Introuvable
    return role


async def role_a_donner(
    db: AsyncSession, role_id: UUID | None, version: int | None, actuel: UUID | None = None
) -> Droits | None:
    """Les droits du rôle, verrouillé : il ne change pas pendant qu'on le donne. None sans rôle. Un rôle désactivé ne se
    donne plus, mais celui qui l'a déjà le garde."""
    if role_id is None:
        return None
    try:
        role = await verrouiller(db, role_id)
    except Introuvable:
        raise Refus("Ce rôle n'existe pas.", 422) from None
    if role.version != version:
        raise Refus("Ce rôle a changé entre-temps. Recharge la page.")
    if not role.actif and role.id != actuel:
        raise Refus("Ce rôle est désactivé : choisis-en un autre.", 422)
    return await droits_du_role(db, role.id)


async def _suiveurs(db: AsyncSession, role_id: UUID, *, verrou: bool = False) -> list[Collaborateur]:
    requete = (
        select(Collaborateur)
        .where(Collaborateur.role_id == role_id, Collaborateur.sur_mesure.is_(False))
        .order_by(Collaborateur.id)
    )
    if verrou:
        requete = requete.with_for_update().execution_options(populate_existing=True)
    return list((await db.scalars(requete)).all())


async def _droits_effectifs(db: AsyncSession, collaborateur_id: UUID) -> Droits:
    lignes = await db.execute(
        select(Permission.module, Permission.action).where(Permission.collaborateur_id == collaborateur_id)
    )
    return {(module, Action(action)) for module, action in lignes}


async def _resumer(db: AsyncSession, role: RoleCollaborateur) -> RoleDetail:
    droits = await droits_du_role(db, role.id)
    membres = (
        await db.execute(
            select(Collaborateur.id, Collaborateur.prenom, Collaborateur.nom, Collaborateur.sur_mesure)
            .where(Collaborateur.role_id == role.id)
            .order_by(Collaborateur.nom, Collaborateur.prenom)
        )
    ).all()
    return RoleDetail(
        id=role.id,
        nom=role.nom,
        description=role.description,
        actif=role.actif,
        version=role.version,
        nb_suivent=sum(not m.sur_mesure for m in membres),
        nb_sur_mesure=sum(m.sur_mesure for m in membres),
        nb_droits=len(droits),
        nb_droits_sensibles=len(droits & SENSIBLES),
        droits=en_liste(droits),
        sur_mesure=[PersonneTouchee(id=m.id, nom=f"{m.prenom} {m.nom}") for m in membres if m.sur_mesure],
    )


async def lister(db: AsyncSession) -> list[RoleResume]:
    roles = (await db.scalars(select(RoleCollaborateur).order_by(RoleCollaborateur.nom))).all()
    return [RoleResume(**(await _resumer(db, r)).model_dump()) for r in roles]


async def detail(db: AsyncSession, role_id: UUID) -> RoleDetail:
    role = await db.get(RoleCollaborateur, role_id)
    if role is None:
        raise Introuvable
    return await _resumer(db, role)


def _nom_et_droits(entree: RoleEntree | RoleModifEntree) -> tuple[str, Droits]:
    normalise = normaliser(entree.nom)
    # Quelques caractères s'allongent une fois normalisés (« ß », ligatures).
    if normalise in RESERVES or not normalise or len(normalise) > 100:
        raise Refus("Choisis un autre nom pour ce rôle.", 422)
    droits = droits_valides(entree.droits)
    if not droits:
        raise Refus("Un rôle a au moins un droit.", 422)
    return normalise, droits


async def _ecrire(db: AsyncSession) -> None:
    try:
        await db.flush()
    except IntegrityError as erreur:
        await db.rollback()
        if getattr(erreur.orig, "sqlstate", None) != VIOLATION_UNICITE:
            raise
        raise Refus("Un autre rôle porte déjà ce nom.") from None


async def creer(db: AsyncSession, auteur: Acces, entree: RoleEntree, ip: str) -> RoleDetail:
    normalise, droits = _nom_et_droits(entree)
    role = RoleCollaborateur(nom=entree.nom, nom_normalise=normalise, description=entree.description)
    db.add(role)
    await _ecrire(db)
    db.add_all(PermissionRole(role_id=role.id, module=m, action=a) for m, a in droits)
    journaliser(
        db, "role_cree", auteur.utilisateur, cible_type="role", cible_id=role.id,
        details={"nom": role.nom, "droits": textes(droits), "motif": entree.motif}, adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
    return await detail(db, role.id)


async def apercu(db: AsyncSession, role_id: UUID, entree: RoleApercuEntree) -> ApercuRole:
    role = await db.get(RoleCollaborateur, role_id)
    if role is None:
        raise Introuvable
    avant, apres = await droits_du_role(db, role_id), droits_valides(entree.droits)
    touches = []
    for c in await _suiveurs(db, role_id):
        # Comme à l'enregistrement : celui dont les droits ont divergé ne suit plus.
        if await _droits_effectifs(db, c.id) != avant:
            continue
        active = c.utilisateur_id is not None and await double_auth_active(db, c.utilisateur_id)
        touches.append(
            PersonneTouchee(
                id=c.id,
                nom=f"{c.prenom} {c.nom}",
                double_auth_a_activer=bool(apres & SENSIBLES) and not active,
            )
        )
    return ApercuRole(
        version=role.version, ajoutes=en_liste(apres - avant), retires=en_liste(avant - apres), touches=touches
    )


async def modifier(db: AsyncSession, auteur: Acces, role_id: UUID, entree: RoleModifEntree, ip: str) -> RoleDetail:
    normalise, droits = _nom_et_droits(entree)
    role = await verrouiller(db, role_id)
    if role.version != entree.version:
        raise Refus(MESSAGE_CHANGE)
    avant = await droits_du_role(db, role_id)
    suiveurs = []
    if droits != avant:
        for c in await _suiveurs(db, role_id, verrou=True):
            if await _droits_effectifs(db, c.id) == avant:
                suiveurs.append(c)
            else:
                # Ses droits ont été écrits sans passer par ici (l'API d'avant la spec 059, pendant un déploiement ou un
                # retour en arrière) : il est sur mesure, et ses droits ne sont pas écrasés.
                c.sur_mesure = True
                c.version += 1
    await toujours_super_admin(db, auteur)
    # Les personnes montrées par l'aperçu, ni plus ni moins.
    if droits != avant and {c.id for c in suiveurs} != set(entree.suiveurs):
        raise Refus("Les collaborateurs qui suivent ce rôle ont changé. Revois l'aperçu.")
    for c in suiveurs:
        refuser_sensibles_ajoutes(c, droits - avant)
    details: dict[str, Any] = {
        "avant": {"nom": role.nom, "description": role.description},
        "apres": {"nom": entree.nom, "description": entree.description},
        "ajoutes": textes(droits - avant),
        "retires": textes(avant - droits),
        "collaborateurs": [str(c.id) for c in suiveurs],
        "motif": entree.motif,
    }
    nom_avant = role.nom
    role.nom, role.nom_normalise, role.description = entree.nom, normalise, entree.description
    role.version += 1
    await _ecrire(db)
    if droits != avant:
        await db.execute(delete(PermissionRole).where(PermissionRole.role_id == role_id))
        db.add_all(PermissionRole(role_id=role_id, module=m, action=a) for m, a in droits)
    for c in suiveurs:
        await db.execute(delete(Permission).where(Permission.collaborateur_id == c.id))
        db.add_all(Permission(collaborateur_id=c.id, module=m, action=a) for m, a in droits)
        c.version += 1
        journaliser(
            db, "droits_modifies", auteur.utilisateur, cible_type="collaborateur", cible_id=c.id,
            perimetre=c.perimetre_dre or "national",
            details={"role_avant": nom_avant, "role_apres": role.nom, "ajoutes": details["ajoutes"], "retires": details["retires"],
                     "motif": entree.motif}, adresse_ip=ip,
        )  # fmt: skip
    journaliser(
        db, "role_modifie", auteur.utilisateur, cible_type="role", cible_id=role_id, details=details, adresse_ip=ip
    )
    await db.commit()
    return await detail(db, role_id)


async def changer_actif(db: AsyncSession, auteur: Acces, role_id: UUID, actif: bool, motif: str, ip: str) -> RoleDetail:
    role = await verrouiller(db, role_id)
    if role.actif is actif:
        raise Refus("Ce rôle est déjà dans cet état.")
    await toujours_super_admin(db, auteur)
    role.actif = actif
    role.version += 1
    nombre = await db.scalar(select(func.count()).select_from(Collaborateur).where(Collaborateur.role_id == role_id))
    journaliser(
        db, "role_reactive" if actif else "role_desactive", auteur.utilisateur, cible_type="role", cible_id=role_id,
        details={"nom": role.nom, "collaborateurs": nombre, "motif": motif}, adresse_ip=ip,
    )  # fmt: skip
    await db.commit()
    return await detail(db, role_id)
