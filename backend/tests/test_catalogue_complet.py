"""Catalogue complet des droits (spec 060) : activité, maintenance, référentiel et cartes délégables ; collaborateurs
et rôles réservés ; la migration ne retire ni n'ajoute aucun accès."""

from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import select, text

from alembic import command
from app.admin.catalogue import MODULES, RESERVES
from app.admin.models import JournalAudit, Permission, PermissionRole, RoleCollaborateur
from app.maintenance import service
from tests.conftest import Navigateur, connecter_admin

ACTIVITE = "/api/admin/activite/audience"
EXPORT_ACTIVITE = "/api/admin/activite/audience/export.csv"
MAINTENANCE = "/api/admin/maintenance"
PUBLIC = "/api/referentiel/axes"
MOI = "/api/admin/moi"
REFERENTIEL = "/api/admin/referentiel"
INSCRITS = "/api/admin/inscrits"
ROLES = "/api/admin/roles"
COLLABORATEURS = "/api/admin/collaborateurs"
MOTIF = "Essai de la spec 060"

TABLEAU = ("tableau_de_bord", "consulter")


@pytest.fixture(autouse=True)
def cache_maintenance() -> Iterator[None]:
    service.invalider_cache()
    yield
    service.invalider_cache()


def connecte(client: TestClient, creer: Callable[..., Any], identifiant: str, droits: set[tuple[str, str]]) -> Any:
    """Un collaborateur national avec ces droits et la double authentification, connecté dans son navigateur."""
    creer(identifiant, droits=droits | {TABLEAU}, double_auth=True)
    navigateur = Navigateur(client)
    assert connecter_admin(navigateur, identifiant).status_code == 200  # type: ignore[arg-type]
    return navigateur


def refus(en_base: Callable[..., Any]) -> list[str]:
    lignes = en_base(lambda db: db.scalars(select(JournalAudit).where(JournalAudit.action == "acces_refuse"))).all()
    return [ligne.details["droit"] for ligne in lignes]


# Catalogue --------------------------------------------------------------------------------------------------------


def test_le_catalogue_montre_les_nouveaux_modules_les_notes_et_les_reserves(
    client: TestClient, creer_collaborateur: Callable[..., Any]
) -> None:
    creer_collaborateur(super_admin=True, double_auth=True)
    connecter_admin(client)

    catalogue = client.get("/api/admin/catalogue").json()

    modules = {m["id"]: m for m in catalogue["modules"]}
    assert modules["activite"]["actions"] == ["consulter", "exporter"]
    assert modules["maintenance"]["actions"] == ["consulter", "modifier"]
    assert modules["referentiel"]["actions"] == ["creer", "modifier"]
    assert modules["cartes"]["actions"] == ["modifier"]
    # Rien d'annoncé d'avance : la grille ne montre que des modules qui fonctionnent.
    assert "disponible" not in modules["cartes"]
    assert not {"recompenses", "notifications"} & modules.keys()
    assert "Modération" in modules["rapports"]["note"]
    assert [r["id"] for r in catalogue["reserves"]] == ["collaborateurs", "roles", "classement"]
    sensibles = {(d["module"], d["action"]) for d in catalogue["sensibles"]}
    assert {("maintenance", "modifier"), ("referentiel", "creer"), ("referentiel", "modifier")} <= sensibles
    assert ("cartes", "modifier") in sensibles


def test_aucun_module_reserve_nest_dans_la_grille() -> None:
    assert not {identifiant for identifiant, _, _ in RESERVES} & MODULES.keys()


@pytest.mark.parametrize("module, action", [("collaborateurs", "consulter"), ("roles", "modifier")])
def test_un_droit_reserve_ne_se_donne_ni_a_un_role_ni_a_une_personne(
    client: TestClient, creer_collaborateur: Callable[..., Any], module: str, action: str
) -> None:
    creer_collaborateur(super_admin=True, double_auth=True)
    connecter_admin(client)
    droits = [{"module": "tableau_de_bord", "action": "consulter"}, {"module": module, "action": action}]

    role = client.post(ROLES, json={"nom": "Tout", "droits": droits, "motif": MOTIF})
    invite = client.post(
        COLLABORATEURS,
        json={"prenom": "Ama", "nom": "Mensah", "email": "ama@aimes.tg", "droits": droits[:1]},
    )
    assert invite.status_code in (200, 201), invite.text
    grille = client.put(
        f"{COLLABORATEURS}/{invite.json()['collaborateur']['id']}/permissions",
        json={"version": 1, "droits": droits, "motif": MOTIF},
    )

    assert (role.status_code, grille.status_code) == (422, 422)
    assert "Droit inconnu" in role.json()["detail"]
    assert "Droit inconnu" in grille.json()["detail"]


# Activité ---------------------------------------------------------------------------------------------------------


def test_lactivite_se_lit_avec_consulter_et_sexporte_avec_exporter(
    client: TestClient, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    lecteur = connecte(client, creer_collaborateur, "lecteur", {("activite", "consulter")})
    exportateur = connecte(client, creer_collaborateur, "export", {("activite", "consulter"), ("activite", "exporter")})
    sans = connecte(client, creer_collaborateur, "sans", set())

    assert lecteur.get(ACTIVITE).status_code == 200
    assert lecteur.get(EXPORT_ACTIVITE).status_code == 403
    assert exportateur.get(EXPORT_ACTIVITE).status_code == 200
    assert [sans.get(ACTIVITE).status_code, sans.get(EXPORT_ACTIVITE).status_code] == [403, 403]
    assert sorted(refus(en_base)) == ["activite:consulter", "activite:exporter", "activite:exporter"]


def test_un_collaborateur_de_dre_ne_lit_pas_lactivite(
    client: TestClient, creer_collaborateur: Callable[..., Any]
) -> None:
    creer_collaborateur("dre", droits={TABLEAU, ("activite", "consulter")}, perimetre_dre="kara", double_auth=True)
    connecter_admin(client, "dre")

    assert client.get(ACTIVITE).status_code == 403


# Maintenance ------------------------------------------------------------------------------------------------------


def test_consulter_la_maintenance_ne_permet_pas_de_la_changer(
    client: TestClient, creer_collaborateur: Callable[..., Any]
) -> None:
    lecteur = connecte(client, creer_collaborateur, "lecteur", {("maintenance", "consulter")})

    assert lecteur.get(MAINTENANCE).status_code == 200
    assert lecteur.put(MAINTENANCE, json={"maintenance_active": True}).status_code == 403


def test_qui_peut_modifier_la_maintenance_lactive_et_continue_dentrer(
    client: TestClient, creer_collaborateur: Callable[..., Any]
) -> None:
    gestion = connecte(
        client, creer_collaborateur, "gestion", {("maintenance", "consulter"), ("maintenance", "modifier")}
    )
    lecteur = connecte(client, creer_collaborateur, "lecteur", {("maintenance", "consulter")})

    reponse = gestion.put(MAINTENANCE, json={"maintenance_active": True})
    service.invalider_cache()

    assert reponse.status_code == 200, reponse.text
    assert gestion.get(PUBLIC).status_code == 200
    assert gestion.get(MOI).json()["passe_maintenance"] is True
    assert lecteur.get(PUBLIC).status_code == 503
    assert gestion.put(MAINTENANCE, json={"maintenance_active": False}).status_code == 200


def test_un_droit_retire_pendant_la_maintenance_bloque_a_la_requete_suivante(
    client: TestClient, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    gestion = connecte(client, creer_collaborateur, "gestion", {("maintenance", "modifier")})
    assert gestion.put(MAINTENANCE, json={"maintenance_active": True}).status_code == 200
    service.invalider_cache()
    assert gestion.get(PUBLIC).status_code == 200

    en_base(lambda db: db.execute(text("DELETE FROM permission WHERE module = 'maintenance'")))

    assert gestion.get(PUBLIC).status_code == 503


def test_sans_double_authentification_ou_hors_national_on_ne_passe_pas_la_maintenance(
    client: TestClient, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    from app.maintenance.dependances import passe_la_maintenance

    droits = {TABLEAU, ("maintenance", "modifier")}
    creer_collaborateur("sans2fa", droits=droits)
    creer_collaborateur("kara", droits=droits, perimetre_dre="kara", double_auth=True)

    async def verdicts(db: Any) -> list[bool]:
        from app.admin.models import Collaborateur

        collaborateurs = (await db.scalars(select(Collaborateur).order_by(Collaborateur.email))).all()
        return [await passe_la_maintenance(db, c) for c in collaborateurs]

    assert en_base(verdicts) == [False, False]


# Référentiel ------------------------------------------------------------------------------------------------------


@pytest.mark.usefixtures("annuaire")
def test_creer_le_referentiel_ne_permet_pas_de_le_modifier(
    client: TestClient, creer_collaborateur: Callable[..., Any]
) -> None:
    createur = connecte(client, creer_collaborateur, "createur", {("clubs", "consulter"), ("referentiel", "creer")})

    crees = [
        createur.post(
            f"{REFERENTIEL}/dre", json={"code": "oti", "nom": "Oti", "nom_complet": "DRE Oti", "region": "kara"}
        ),
        createur.post(f"{REFERENTIEL}/iesg", json={"dre_code": "kara", "nom": "IESG Nouvelle"}),
        createur.post(f"{REFERENTIEL}/axes", json={"code": "nouvel-axe", "libelle": "Nouvel axe", "description": "Un"}),
        createur.post(f"{REFERENTIEL}/types-activite", json={"code": "forum-sante", "libelle": "Forum santé"}),
    ]
    assert [r.status_code for r in crees] == [201] * 4, [r.text for r in crees]
    dre = crees[0].json()
    assert (
        createur.patch(f"{REFERENTIEL}/dre/oti", json={"version": dre["version"], "nom": "Oti Nord"}).status_code == 403
    )


@pytest.mark.usefixtures("annuaire")
def test_modifier_le_referentiel_exige_le_niveau_national(
    client: TestClient, creer_collaborateur: Callable[..., Any]
) -> None:
    droits = {TABLEAU, ("clubs", "consulter"), ("referentiel", "modifier")}
    creer_collaborateur("national", droits=droits, double_auth=True)
    creer_collaborateur("kara", droits=droits, perimetre_dre="kara", double_auth=True)
    national, kara = Navigateur(client), Navigateur(client)
    connecter_admin(national, "national")  # type: ignore[arg-type]
    connecter_admin(kara, "kara")  # type: ignore[arg-type]
    axe = national.get(f"{REFERENTIEL}/axes").json()[0]

    corps = {"version": axe["version"], "libelle": "Axe renommé"}
    assert kara.patch(f"{REFERENTIEL}/axes/{axe['code']}", json=corps).status_code == 403
    assert national.patch(f"{REFERENTIEL}/axes/{axe['code']}", json=corps).status_code == 200


# Cartes -----------------------------------------------------------------------------------------------------------


def test_sans_le_droit_des_cartes_inscrits_modifier_ne_suspend_plus_une_carte(
    client: TestClient, creer_collaborateur: Callable[..., Any], creer_eleve: Callable[..., Any]
) -> None:
    equipe = connecte(client, creer_collaborateur, "equipe", {("inscrits", "consulter"), ("inscrits", "modifier")})
    eleve = creer_eleve("ama")

    assert equipe.post(f"{INSCRITS}/{eleve.id}/carte/suspendre", json={"motif": MOTIF}).status_code == 403


# Migration --------------------------------------------------------------------------------------------------------


def test_la_migration_ne_fait_gagner_ni_perdre_aucun_acces(
    creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    configuration = Config(Path(__file__).resolve().parents[1] / "alembic.ini")
    creer_collaborateur("gestion", droits={TABLEAU, ("inscrits", "consulter"), ("inscrits", "modifier")})
    creer_collaborateur("fantome", droits={TABLEAU})
    creer_collaborateur("analyste", droits={TABLEAU, ("statistiques", "consulter")})
    creer_collaborateur("suiveur", droits=set())

    command.downgrade(configuration, "c41d9e7a2f58")
    try:
        # L'état d'avant : « Cartes » était un module « à venir », cochable, qui n'ouvrait rien.
        for requete in (
            (
                "INSERT INTO permission (collaborateur_id, module, action) SELECT id, 'cartes', 'consulter' "
                "FROM collaborateur WHERE email IN ('gestion@aimes.tg', 'analyste@aimes.tg')"
            ),
            (
                "INSERT INTO permission (collaborateur_id, module, action) SELECT id, 'cartes', 'modifier' "
                "FROM collaborateur WHERE email = 'fantome@aimes.tg'"
            ),
            "DELETE FROM permission WHERE collaborateur_id = (SELECT id FROM collaborateur WHERE email = 'suiveur@aimes.tg')",
            (
                "INSERT INTO role_collaborateur (id, nom, nom_normalise) VALUES "
                "(gen_random_uuid(), 'Cartes seules', 'cartes seules'), (gen_random_uuid(), 'Guichet', 'guichet')"
            ),
            (
                "INSERT INTO permission_role (role_id, module, action) SELECT id, 'cartes', m FROM role_collaborateur, "
                "unnest(ARRAY['consulter', 'modifier']) m WHERE nom = 'Cartes seules'"
            ),
            (
                "INSERT INTO permission_role (role_id, module, action) SELECT id, m, a FROM role_collaborateur, "
                "(VALUES ('inscrits', 'modifier'), ('cartes', 'consulter')) v(m, a) WHERE nom = 'Guichet'"
            ),
            (
                "INSERT INTO permission (collaborateur_id, module, action) SELECT id, 'cartes', m FROM collaborateur, "
                "unnest(ARRAY['consulter', 'modifier']) m WHERE email = 'suiveur@aimes.tg'"
            ),
            (
                "UPDATE collaborateur SET sur_mesure = false, role_id = (SELECT id FROM role_collaborateur "
                "WHERE nom = 'Cartes seules') WHERE email = 'suiveur@aimes.tg'"
            ),
        ):
            en_base(lambda db, r=requete: db.execute(text(r)))
    finally:
        command.upgrade(configuration, "head")

    async def droits(db: Any) -> dict[str, set[tuple[str, str]]]:
        from app.admin.models import Collaborateur

        lignes = await db.execute(
            select(Collaborateur.email, Permission.module, Permission.action).join(
                Permission, Permission.collaborateur_id == Collaborateur.id
            )
        )
        resultat: dict[str, set[tuple[str, str]]] = {}
        for email, module, action in lignes:
            resultat.setdefault(email.split("@")[0], set()).add((module, str(action)))
        return resultat

    apres = en_base(droits)
    assert apres["gestion"] == {TABLEAU, ("inscrits", "consulter"), ("inscrits", "modifier"), ("cartes", "modifier")}
    assert apres["fantome"] == {TABLEAU}
    assert apres["analyste"] == {TABLEAU, ("statistiques", "consulter")}
    assert apres["suiveur"] == {TABLEAU}

    async def roles(db: Any) -> dict[str, set[tuple[str, str]]]:
        lignes = await db.execute(
            select(RoleCollaborateur.nom, PermissionRole.module, PermissionRole.action).join(
                PermissionRole, PermissionRole.role_id == RoleCollaborateur.id
            )
        )
        resultat: dict[str, set[tuple[str, str]]] = {}
        for nom, module, action in lignes:
            resultat.setdefault(nom, set()).add((module, str(action)))
        return resultat

    par_role = en_base(roles)
    assert par_role["Guichet"] == {("inscrits", "modifier"), ("cartes", "modifier")}
    assert par_role["Cartes seules"] == {TABLEAU}
    tous = set().union(*par_role.values())
    assert not {m for m, _ in tous} & {"activite", "maintenance", "referentiel"}
    assert ("cartes", "consulter") not in tous
