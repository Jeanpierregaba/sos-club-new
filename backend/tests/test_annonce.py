"""Annonce du site officiel (spec 054) : preprod seulement, l'équipe et les comptes de test gardent la bêta."""

import asyncio
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from alembic import command
from app.admin.models import JournalAudit
from app.comptes.models import Role, StatutCompte, Utilisateur
from app.config import settings
from app.maintenance import dependances, service
from app.maintenance.models import EtatSite
from app.seed_preprod import COMPTES
from tests.conftest import Navigateur, connecter_admin
from tests.test_connexion import se_connecter
from tests.test_ouverture_migration import configuration

ETAT = "/api/etat-site"
ANNONCE = "/api/admin/annonce-site-officiel"
PUBLIC = "/api/referentiel/axes"
OFFICIEL = "https://clubsante.org"
CONNECTES = [("ama", Role.eleve), ("prof", Role.encadreur), ("preprod.autre", Role.eleve)]


@pytest.fixture(autouse=True)
def preprod(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(settings, "environnement", "preprod")
    service.invalider_cache()
    yield
    service.invalider_cache()


def activer(en_base: Callable[..., Any], **autres: Any) -> None:
    async def ecrire(db: AsyncSession) -> None:
        etat = await db.get(EtatSite, 1) or EtatSite(id=1)
        etat.annonce_active = True
        for nom, valeur in autres.items():
            setattr(etat, nom, valeur)
        db.add(etat)

    en_base(ecrire)
    service.invalider_cache()


def est_bloque(client: Any) -> bool:
    reponse = client.get(PUBLIC)
    assert reponse.status_code in (200, 503)
    if reponse.status_code == 503:
        assert reponse.headers["x-raison"] == "site_officiel"
        assert "clubsante.org" in reponse.json()["detail"]
    bloque = reponse.status_code == 503
    # L'état du site dit toujours la même chose que la garde.
    assert client.get(ETAT).json() == {"maintenance": False, "site_officiel": OFFICIEL if bloque else None}
    return bloque


# Bascule -------------------------------------------------------------------------------------------------------


def test_le_super_admin_active_puis_desactive_et_le_journal_le_dit_une_fois(
    client: TestClient, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    chef = creer_collaborateur(super_admin=True, double_auth=True)
    connecter_admin(client)
    visiteur = Navigateur(client)
    assert client.get(ANNONCE).json() == {"annonce_active": False, "annonce_le": None}
    assert client.get("/api/admin/moi").json()["annonce_active"] is False

    for _ in range(2):
        reponse = client.put(ANNONCE, json={"annonce_active": True})
        assert reponse.status_code == 200
        assert reponse.json()["annonce_active"] is True
        assert reponse.json()["annonce_le"] is not None
    assert est_bloque(visiteur)
    assert not est_bloque(client)
    assert client.get("/api/admin/moi").json()["annonce_active"] is True

    for _ in range(2):
        assert client.put(ANNONCE, json={"annonce_active": False}).json()["annonce_active"] is False
    assert not est_bloque(visiteur)

    entrees = en_base(
        lambda db: db.execute(
            select(JournalAudit.action, JournalAudit.auteur_id)
            .where(JournalAudit.action.like("annonce%"))
            .order_by(JournalAudit.quand)
        )
    ).all()
    assert [tuple(e) for e in entrees] == [("annonce_activee", chef.id), ("annonce_desactivee", chef.id)]


@pytest.mark.parametrize("super_admin, double_auth", [(False, True), (True, False)])
def test_seul_un_super_admin_protege_bascule(
    client: TestClient,
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
    super_admin: bool,
    double_auth: bool,
) -> None:
    creer_collaborateur(super_admin=super_admin, double_auth=double_auth, droits={("tableau_de_bord", "consulter")})
    if double_auth:
        connecter_admin(client)
    else:
        se_connecter(client, "chef")

    assert client.put(ANNONCE, json={"annonce_active": True}).status_code == 403
    assert client.get(ANNONCE).status_code == 403


@pytest.mark.parametrize("environnement", ["prod", "develop"])
def test_hors_preprod_rien_nexiste(
    client: TestClient,
    creer_collaborateur: Callable[..., Any],
    en_base: Callable[..., Any],
    monkeypatch: pytest.MonkeyPatch,
    environnement: str,
) -> None:
    monkeypatch.setattr(settings, "environnement", environnement)
    activer(en_base)
    visiteur = Navigateur(client)
    creer_collaborateur(super_admin=True, double_auth=True)
    connecter_admin(client)

    assert not est_bloque(visiteur)
    assert client.get(ANNONCE).status_code == 404
    assert client.put(ANNONCE, json={"annonce_active": True}).status_code == 404
    assert client.get("/api/admin/moi").json()["annonce_active"] is False
    journal = select(func.count()).select_from(JournalAudit).where(JournalAudit.action.like("annonce%"))
    assert en_base(lambda db: db.scalar(journal)) == 0


def test_des_bascules_simultanees_ne_comptent_quune_fois(
    client: TestClient, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    creer_collaborateur(super_admin=True, double_auth=True)
    connecter_admin(client)
    activer(en_base, annonce_active=False)

    def basculer(chemin: str, corps: dict[str, bool]) -> int:
        return client.put(chemin, json=corps).status_code

    async def ensemble() -> list[int]:
        annonces = [asyncio.to_thread(basculer, ANNONCE, {"annonce_active": True}) for _ in range(4)]
        maintenance = asyncio.to_thread(basculer, "/api/admin/maintenance", {"maintenance_active": True})
        return await asyncio.gather(*annonces, maintenance)

    assert asyncio.run(ensemble()) == [200] * 5

    actions = en_base(
        lambda db: db.scalars(
            select(JournalAudit.action).where(JournalAudit.action.in_(["annonce_activee", "maintenance_activee"]))
        )
    )
    assert sorted(actions) == ["annonce_activee", "maintenance_activee"]
    # Aucune des deux bascules n'efface l'autre, en base comme en cache.
    assert Navigateur(client).get(PUBLIC).headers["x-raison"] == "maintenance"
    assert en_base(service.etat_actuel).annonce_active is True


# Garde ---------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("identifiant, role", CONNECTES)
def test_un_compte_ordinaire_voit_lannonce(
    client: TestClient,
    creer_utilisateur: Callable[..., Utilisateur],
    en_base: Callable[..., Any],
    identifiant: str,
    role: Role,
) -> None:
    creer_utilisateur(identifiant, role, email=f"{identifiant}@exemple.tg")
    assert se_connecter(client, identifiant).status_code == 200
    assert not est_bloque(client)

    activer(en_base)

    assert est_bloque(client)
    assert client.get("/api/comptes/moi").status_code == 200
    assert client.post("/api/comptes/deconnexion").status_code == 204
    assert est_bloque(client)


def test_les_comptes_de_test_sont_ceux_du_seed() -> None:
    assert {compte[0] for compte in COMPTES} == dependances.COMPTES_DE_TEST


@pytest.mark.parametrize("identifiant, role", [(c[0], c[3]) for c in COMPTES])
def test_un_compte_de_test_garde_la_beta(
    client: TestClient,
    creer_utilisateur: Callable[..., Utilisateur],
    en_base: Callable[..., Any],
    identifiant: str,
    role: Role,
) -> None:
    creer_utilisateur(identifiant, role, email=f"{identifiant}@exemple.tg")
    activer(en_base)
    se_connecter(client, identifiant)

    assert not est_bloque(client)


def test_un_compte_de_test_suspendu_na_plus_de_passage(
    client: TestClient, creer_utilisateur: Callable[..., Utilisateur], en_base: Callable[..., Any]
) -> None:
    compte = creer_utilisateur("preprod.eleve", Role.eleve)
    se_connecter(client, "preprod.eleve")
    activer(en_base)
    assert not est_bloque(client)

    en_base(
        lambda db: db.execute(
            update(Utilisateur).where(Utilisateur.id == compte.id).values(statut=StatutCompte.suspendu)
        )
    )

    assert est_bloque(client)


def test_un_collaborateur_garde_la_beta_jusqua_la_fin_de_son_acces(
    client: TestClient, creer_collaborateur: Callable[..., Any], en_base: Callable[..., Any]
) -> None:
    from app.admin.models import Collaborateur

    compte = creer_collaborateur("analyste", droits={("tableau_de_bord", "consulter")}, double_auth=True)
    connecter_admin(client, "analyste")
    activer(en_base)
    assert not est_bloque(client)

    en_base(
        lambda db: db.execute(
            update(Collaborateur)
            .where(Collaborateur.utilisateur_id == compte.id)
            .values(fin_acces=datetime.now(UTC) - timedelta(minutes=1))
        )
    )

    assert est_bloque(client)


def test_un_compte_admin_sans_profil_est_bloque(
    client: TestClient, creer_utilisateur: Callable[..., Utilisateur], en_base: Callable[..., Any]
) -> None:
    creer_utilisateur("orphelin", Role.admin, email="orphelin@exemple.tg")
    activer(en_base)
    se_connecter(client, "orphelin")

    assert est_bloque(client)


def test_activation_et_mot_de_passe_restent_possibles(client: TestClient, en_base: Callable[..., Any]) -> None:
    activer(en_base)

    for chemin, corps in [
        ("/api/activation/info", {"jeton": "inconnu"}),
        ("/api/activation", {"jeton": "inconnu", "identifiant": "x", "mot_de_passe": "y"}),
        ("/api/comptes/mot-de-passe-oublie", {"email": "personne@exemple.tg"}),
        ("/api/comptes/mot-de-passe-oublie/verification", {"jeton": "inconnu"}),
        ("/api/comptes/mot-de-passe-oublie/choix", {"jeton": "inconnu", "nouveau": "Motdepasse-2026"}),
        ("/api/comptes/connexion/code", {"jeton": "inconnu", "code": "123456"}),
    ]:
        assert client.post(chemin, json=corps).status_code != 503, chemin
    # L'inscription, elle, est fermée, comme l'administration sans connexion.
    assert client.post("/api/eleves/inscription", json={}).status_code == 503
    assert client.get("/api/admin/moi").status_code == 503
    assert client.get("/health").status_code == 200


def test_la_maintenance_lemporte(
    client: TestClient, creer_utilisateur: Callable[..., Utilisateur], en_base: Callable[..., Any]
) -> None:
    creer_utilisateur("preprod.eleve", Role.eleve)
    se_connecter(client, "preprod.eleve")
    activer(en_base, maintenance_active=True)

    reponse = client.get(PUBLIC)

    assert reponse.status_code == 503
    assert reponse.headers["x-raison"] == "maintenance"


def test_un_etat_illisible_ferme_le_site(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    async def panne(_: Any) -> EtatSite:
        raise RuntimeError

    monkeypatch.setattr(service, "etat_actuel", panne)

    assert client.get(PUBLIC).status_code == 503


# Migration -----------------------------------------------------------------------------------------------------


def test_la_migration_monte_et_descend(en_base: Callable[..., Any]) -> None:
    colonnes = text(
        "SELECT count(*) FROM information_schema.columns WHERE column_name LIKE 'annonce_%'"
        " AND table_name = 'etat_site'"
    )
    command.downgrade(configuration(), "5e3a9c71d204")
    try:
        assert en_base(lambda db: db.scalar(colonnes)) == 0
    finally:
        command.upgrade(configuration(), "head")
    assert en_base(lambda db: db.scalar(colonnes)) == 3
