"""Migration des rôles (spec 059) : elle ne change les droits de personne."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from alembic.config import Config
from sqlalchemy import select, text

from alembic import command
from app.admin.models import Collaborateur, Permission, PermissionRole, RoleCollaborateur

AVANT = "e2c8a5f0b631"


def lire(en_base: Callable[..., Any]) -> set[tuple[Any, ...]]:
    async def _lire(db: Any) -> set[tuple[Any, ...]]:
        lignes = await db.execute(select(Permission.collaborateur_id, Permission.module, Permission.action))
        return {tuple(ligne) for ligne in lignes}

    return en_base(_lire)


def test_chacun_garde_exactement_ses_droits(
    creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    analyste = {("tableau_de_bord", "consulter"), ("statistiques", "consulter"), ("statistiques", "exporter")}
    cas = {
        "suit": ("analyste", analyste),
        "moins": ("analyste", analyste - {("statistiques", "exporter")}),
        "plus": ("analyste", analyste | {("journal", "consulter")}),
        "sans": (None, analyste),
    }
    for identifiant, (_, droits) in cas.items():
        creer_collaborateur(identifiant, droits=droits)
    creer_collaborateur("chef", super_admin=True)
    avant = lire(en_base)
    configuration = Config(Path(__file__).resolve().parents[1] / "alembic.ini")
    command.downgrade(configuration, AVANT)
    try:
        for identifiant, (role, _) in cas.items():
            en_base(
                lambda db, i=identifiant, r=role: db.execute(
                    text("UPDATE collaborateur SET role_depart = :r WHERE email = :e"),
                    {"r": r, "e": f"{i}@aimes.tg"},
                )
            )
        en_base(lambda db: db.execute(text("UPDATE collaborateur SET role_depart = 'analyste' WHERE super_admin")))
    finally:
        command.upgrade(configuration, "head")

    assert lire(en_base) == avant

    async def etats(db: Any) -> dict[str, tuple[str | None, bool]]:
        lignes = await db.execute(
            select(Collaborateur.email, RoleCollaborateur.code, Collaborateur.sur_mesure).outerjoin(
                RoleCollaborateur, RoleCollaborateur.id == Collaborateur.role_id
            )
        )
        return {email.split("@")[0]: (code, sur_mesure) for email, code, sur_mesure in lignes}

    assert en_base(etats) == {
        "suit": ("analyste", False),
        "moins": ("analyste", True),
        "plus": ("analyste", True),
        "sans": (None, True),
        "chef": (None, True),
    }

    async def roles(db: Any) -> dict[str, set[tuple[str, str]]]:
        lignes = await db.execute(
            select(RoleCollaborateur.code, PermissionRole.module, PermissionRole.action).join(
                PermissionRole, PermissionRole.role_id == RoleCollaborateur.id
            )
        )
        resultat: dict[str, set[tuple[str, str]]] = {}
        for code, module, action in lignes:
            resultat.setdefault(code, set()).add((module, action))
        return resultat

    # Figés au jour de la migration : le catalogue peut grandir ensuite sans les changer. La spec 060 retire au rôle
    # national « Cartes : consulter », qui n'ouvrait rien (54 droits repris, 53 après elle), et la migration des modules
    # « à venir » ses 4 droits « Récompenses » et « Notifications et assistance » (49). La spec 073 retire
    # « Bibliothèque : soumettre » à ceux qui l'avaient (48, et 8 pour les deux gestionnaires). La spec 079 réserve
    # l'écriture des points aux super-administrateurs et retire « Points et classements : modifier » (47).
    repris = en_base(roles)
    assert {code: len(droits) for code, droits in repris.items()} == {
        "admin_national": 47,
        "moderateur": 9,
        "gestionnaire_contenus": 8,
        "gestionnaire_pedagogique": 8,
        "gestionnaire_clubs": 8,
        "gestionnaire_agenda": 9,
        "analyste": 3,
    }
    assert repris["analyste"] == analyste
